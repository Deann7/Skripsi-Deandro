#!/usr/bin/env python3
"""One diagnostic on-prem load-sweep campaign with per-run evidence capture.

Uses the same topology and two conditions as the earlier experiment. Every
measured repetition restarts only the UE pod. Condition changes roll out the
NF workloads once at the boundary; the script restores the mesh/2-UE state at
exit. All outputs are timestamped and flushed after each run for recovery.
"""
import csv
import json
import re
import statistics
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import run_onprem_load_sweep as base

LOADS = (1, 2, 4, 8, 16, 32)
CONDITIONS = ("baseline_no_mtls", "sbi_mtls_permissive")
RESULTS = Path("/home/dean/skripsi/results")


def now():
    return datetime.now(timezone.utc)


def iso(dt=None):
    return (dt or now()).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def json_field(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def pod_info(pod):
    try:
        data = json.loads(base.kubectl("-n", base.NAMESPACE, "get", "pod", pod, "-o", "json"))
    except Exception as exc:
        return {"pod": pod, "phase": "unavailable", "ready": False,
                "restart_count": "", "containers": [], "error": str(exc)}
    statuses = data.get("status", {}).get("containerStatuses", [])
    ready_condition = next((c.get("status") for c in data.get("status", {}).get("conditions", [])
                            if c.get("type") == "Ready"), "Unknown")
    return {"pod": pod, "phase": data.get("status", {}).get("phase", "Unknown"),
            "ready": ready_condition == "True",
            "restart_count": sum(int(c.get("restartCount", 0)) for c in statuses),
            "containers": [{"name": c.get("name"), "ready": c.get("ready"),
                            "restartCount": c.get("restartCount", 0),
                            "state": c.get("state", {})} for c in statuses],
            "error": ""}


def run_events(started, old_pod, new_pod):
    output = base.kubectl("-n", base.NAMESPACE, "get", "events", "-o", "json", check=False)
    try:
        items = json.loads(output).get("items", [])
    except json.JSONDecodeError:
        return [], "event_list_parse_failed"
    selected = []
    interesting = {"BackOff", "Failed", "Unhealthy", "Killing", "Started", "Pulled",
                   "Scheduled", "Created", "FailedScheduling", "FailedMount"}
    for item in items:
        involved = item.get("regarding", item.get("involvedObject", {}))
        name = involved.get("name", "")
        is_ue = name in {old_pod, new_pod} or name.startswith("ueransim-gnb-ues-")
        reason = item.get("reason", "")
        if not is_ue and item.get("type") != "Warning" and reason not in interesting:
            continue
        stamp = (item.get("eventTime") or item.get("lastTimestamp") or item.get("firstTimestamp")
                 or item.get("metadata", {}).get("creationTimestamp"))
        if stamp:
            try:
                event_time = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
                if event_time < started:
                    continue
            except ValueError:
                pass
        selected.append({"time": stamp or "", "type": item.get("type", ""),
                         "reason": reason, "count": item.get("count", 1),
                         "object_kind": involved.get("kind", ""), "object_name": name,
                         "message": item.get("note", item.get("message", ""))})
    return selected, ""


def top_rows(pod=None):
    if pod:
        output = base.kubectl("-n", base.NAMESPACE, "top", "pod", pod,
                              "--containers", "--no-headers", check=False, timeout=12)
    else:
        output = base.kubectl("-n", base.NAMESPACE, "top", "pod", "--containers",
                              "--no-headers", check=False, timeout=12)
    rows = []
    for line in output.splitlines():
        parts = line.split()
        if len(parts) != 4:
            continue
        try:
            rows.append({"pod": parts[0], "container": parts[1],
                         "cpu_millicores": round(base.parse_cpu(parts[2]), 6),
                         "memory_mib": round(base.parse_memory(parts[3]), 6)})
        except ValueError:
            continue
    return rows, output.strip()


def events_text(rows):
    if not rows:
        return "none"
    return "; ".join(f"{e['type']}:{e['reason']}:{e['object_name']} x{e['count']}" for e in rows)


def collect_attach(condition, load, run, output_dir):
    started_dt = now()
    started = iso(started_dt)
    old_pod = base.get_ue_pod()
    old_info = pod_info(old_pod)

    # Capture short-lived resource peaks during the UE restart/attach window,
    # not only a single post-run snapshot. kubectl top is sampled every 2s.
    sample_path = output_dir / "load_sweep_diagnostic_resource_timeseries.csv"
    sample_fields = ["condition", "concurrent_ues", "run", "sampled_at_utc",
                     "pod", "container", "cpu_millicores", "memory_mib", "error"]
    sample_lock = threading.Lock()
    sample_stop = threading.Event()
    samples = []

    def sample_resources():
        while not sample_stop.is_set():
            sampled_at = iso()
            try:
                values, raw = top_rows()
                if not values:
                    samples.append({"condition": condition, "concurrent_ues": load,
                                    "run": run, "sampled_at_utc": sampled_at,
                                    "pod": "", "container": "", "cpu_millicores": "",
                                    "memory_mib": "", "error": raw or "no_metrics_rows"})
                else:
                    samples.extend({"condition": condition, "concurrent_ues": load,
                                    "run": run, "sampled_at_utc": sampled_at,
                                    **value, "error": ""} for value in values)
            except Exception as exc:
                samples.append({"condition": condition, "concurrent_ues": load,
                                "run": run, "sampled_at_utc": sampled_at,
                                "pod": "", "container": "", "cpu_millicores": "",
                                "memory_mib": "", "error": str(exc)})
            sample_stop.wait(2)

    sampler = threading.Thread(target=sample_resources, daemon=True)
    sampler.start()
    delete_result = base.kubectl("-n", base.NAMESPACE, "delete", "pod", old_pod,
                                 "--wait=false", check=False)
    new_pod = base.wait_new_ue(old_pod)
    ready_dt = now()
    ready_info = pod_info(new_pod)

    deadline = time.time() + 120
    log_text = ""
    events = {base.imsi(i): {} for i in range(1, load + 1)}
    while time.time() < deadline:
        log_text = base.kubectl("--request-timeout=15s", "-n", base.NAMESPACE,
                                "logs", new_pod, "--timestamps=true", check=False,
                                timeout=25)
        # Strip kubectl's RFC3339 prefix to reuse the timestamped UERANSIM parser,
        # while preserving the untouched log in its per-run archive.
        normalized = "\n".join(line.split(" ", 1)[1] if re.match(r"^\d{4}-\d\d-\d\dT", line)
                                 and " " in line else line for line in log_text.splitlines())
        events = base.parse_events(normalized, [base.imsi(i) for i in range(1, load + 1)])
        if all("pdu_success" in item for item in events.values()):
            break
        time.sleep(1)

    finished_dt = now()
    finished = iso(finished_dt)
    sample_stop.set()
    sampler.join(timeout=15)
    if not sample_path.exists():
        with sample_path.open("w", newline="") as stream:
            csv.DictWriter(stream, fieldnames=sample_fields).writeheader()
    with sample_path.open("a", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=sample_fields)
        writer.writerows(samples)
        stream.flush()
    log_rel = Path("load_sweep_diagnostic_logs") / condition / f"ue{load}_run{run:02d}.log"
    log_path = output_dir / log_rel
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(log_text, encoding="utf-8")

    # Preserve time-aligned core logs so attach-stage delays can be matched to
    # registration/session procedures and failures/restarts in the network.
    core_log_dir = output_dir / "load_sweep_diagnostic_core_logs" / condition / f"ue{load}_run{run:02d}"
    core_log_dir.mkdir(parents=True, exist_ok=True)
    core_log_pods = [(f"open5gs-{nf}", f"open5gs-{nf}") for nf in base.SIDECAR_NFS]
    core_log_pods += [("open5gs-upf", "open5gs-upf"), ("ueransim-gnb", "gnodeb")]
    for deployment, container in core_log_pods:
        text = base.kubectl("--request-timeout=15s", "-n", base.NAMESPACE, "logs",
                            f"deployment/{deployment}", "-c", container,
                            f"--since-time={started}", "--timestamps=true", check=False,
                            timeout=25)
        (core_log_dir / f"{deployment}.log").write_text(text, encoding="utf-8")

    after_info = pod_info(new_pod)
    ue_top, ue_top_raw = top_rows(new_pod)
    all_top, all_top_raw = top_rows()
    collected = iso()
    k8s_events, event_error = run_events(started_dt, old_pod, new_pod)
    event_path = output_dir / "load_sweep_diagnostic_events.jsonl"
    with event_path.open("a", encoding="utf-8") as stream:
        for event in k8s_events:
            stream.write(json_field({"condition": condition, "concurrent_ues": load,
                                     "run": run, **event}) + "\n")

    metric_rows = []
    for subscriber, data in events.items():
        needed = ("rrc", "registration", "pdu_request", "pdu_success")
        ok = all(name in data for name in needed)
        row = {"condition": condition, "concurrent_ues": load, "run": run,
               "imsi": subscriber, "success": int(ok), "failure_reason": "",
               "registration_latency_ms": "", "pdu_latency_ms": "",
               "total_attach_latency_ms": "", "started_at_utc": started,
               "finished_at_utc": finished, "latency_event_source_pod": new_pod,
               "run_log_file": str(log_rel)}
        if ok:
            row["registration_latency_ms"] = round((data["registration"]-data["rrc"]).total_seconds()*1000, 3)
            row["pdu_latency_ms"] = round((data["pdu_success"]-data["pdu_request"]).total_seconds()*1000, 3)
            row["total_attach_latency_ms"] = round((data["pdu_success"]-data["rrc"]).total_seconds()*1000, 3)
        else:
            row["failure_reason"] = "missing_" + "_".join(name for name in needed if name not in data)
        metric_rows.append(row)

    all_top_file = output_dir / "load_sweep_diagnostic_resource_pods.csv"
    if not all_top_file.exists():
        all_top_fields = ["condition", "concurrent_ues", "run", "collected_at_utc", "pod", "container", "cpu_millicores", "memory_mib"]
        with all_top_file.open("w", newline="") as stream:
            csv.DictWriter(stream, fieldnames=all_top_fields).writeheader()
    with all_top_file.open("a", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["condition", "concurrent_ues", "run", "collected_at_utc", "pod", "container", "cpu_millicores", "memory_mib"])
        for item in all_top:
            writer.writerow({"condition": condition, "concurrent_ues": load, "run": run,
                             "collected_at_utc": collected, **item})

    run_result = {"condition": condition, "concurrent_ues": load, "run": run,
                  "started_at_utc": started, "ue_pod_delete_finished_at_utc": iso(ready_dt),
                  "finished_at_utc": finished, "old_ue_pod": old_pod, "new_ue_pod": new_pod,
                  "old_pod_phase": old_info["phase"], "old_pod_ready_before_delete": old_info["ready"],
                  "old_pod_restart_count": old_info["restart_count"],
                  "new_pod_phase_after_attach": after_info["phase"],
                  "new_pod_ready_after_attach": after_info["ready"],
                  "new_pod_restart_count_after_attach": after_info["restart_count"],
                  "new_pod_containers_after_attach_json": json_field(after_info["containers"]),
                  "ready_at_start": ready_info["ready"], "successful_ues": sum(r["success"] for r in metric_rows),
                  "expected_ues": load, "event_count": len(k8s_events),
                  "event_reasons": events_text(k8s_events), "event_query_error": event_error,
                  "pod_cpu_ram_snapshot_at_utc": collected,
                  "ue_top_rows_json": json_field(ue_top), "ue_top_raw": ue_top_raw,
                  "kubectl_delete_result": delete_result.strip(), "run_log_file": str(log_rel),
                  "ueransim_log_bytes": len(log_text.encode("utf-8")),
                  "raw_event_window_start": started}
    return metric_rows, run_result, all_top


def capture_envoy(condition, load, point_start, output_dir, summary_writer, summary_file):
    if condition != "sbi_mtls_permissive":
        return
    outdir = output_dir / "load_sweep_diagnostic_envoy_logs"
    outdir.mkdir(exist_ok=True)
    mtls = plaintext = 0
    records = []
    for nf in base.SIDECAR_NFS:
        text = base.kubectl("-n", base.NAMESPACE, "logs", f"deployment/open5gs-{nf}",
                            "-c", "istio-proxy", f"--since-time={point_start}", check=False)
        path = outdir / f"{condition}_ue{load}_{nf}.log"
        path.write_text(text, encoding="utf-8")
        n_mtls = len(base.NAMED_CLUSTER_RE.findall(text))
        n_plain = len(base.PASSTHROUGH_RE.findall(text))
        mtls += n_mtls
        plaintext += n_plain
        records.append({"nf": nf, "file": str(path.relative_to(output_dir)),
                        "mtls_classified": n_mtls, "passthrough_classified": n_plain,
                        "raw_log_bytes": len(text.encode("utf-8"))})
    total = mtls + plaintext
    summary_writer.writerow({"condition": condition, "concurrent_ues": load,
                             "window_started_utc": point_start, "mtls_requests": mtls,
                             "plaintext_requests": plaintext, "identified_requests": total,
                             "coverage_pct": round(100*mtls/total, 4) if total else "",
                             "per_nf_json": json_field(records)})
    summary_file.flush()


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--repetitions", type=int, default=20)
    parser.add_argument("--loads", default=",".join(map(str, LOADS)))
    parser.add_argument("--output-dir", default=str(RESULTS))
    args = parser.parse_args()
    loads = [int(x) for x in args.loads.split(",")]
    if args.repetitions < 1 or not loads or any(x not in LOADS for x in loads):
        raise SystemExit("repetitions harus positif; loads harus dipilih dari 1,2,4,8,16,32")
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    raw_path = out / f"load_sweep_diagnostic_raw_{stamp}.csv"
    runs_path = out / f"load_sweep_diagnostic_runs_{stamp}.csv"
    coverage_path = out / f"load_sweep_diagnostic_coverage_{stamp}.csv"

    # Fail closed if the current kube context is not the known on-prem k3s node.
    nodes = json.loads(base.kubectl("get", "nodes", "-o", "json"))["items"]
    internal_ips = {address["address"] for node in nodes
                    for address in node.get("status", {}).get("addresses", [])
                    if address.get("type") == "InternalIP"}
    if "192.168.1.30" not in internal_ips:
        raise SystemExit(f"Berhenti: cluster aktif bukan node on-prem yang tervalidasi; InternalIP={sorted(internal_ips)}")
    base.validate_cluster()
    base.provision_subscribers(max(loads))

    raw_fields = ["condition", "concurrent_ues", "run", "imsi", "success", "failure_reason",
                  "registration_latency_ms", "pdu_latency_ms", "total_attach_latency_ms",
                  "started_at_utc", "finished_at_utc", "latency_event_source_pod", "run_log_file"]
    run_fields = ["condition", "concurrent_ues", "run", "started_at_utc", "ue_pod_delete_finished_at_utc",
                  "finished_at_utc", "old_ue_pod", "new_ue_pod", "old_pod_phase",
                  "old_pod_ready_before_delete", "old_pod_restart_count", "new_pod_phase_after_attach",
                  "new_pod_ready_after_attach", "new_pod_restart_count_after_attach",
                  "new_pod_containers_after_attach_json", "ready_at_start", "successful_ues",
                  "expected_ues", "event_count", "event_reasons", "event_query_error",
                  "pod_cpu_ram_snapshot_at_utc", "ue_top_rows_json", "ue_top_raw",
                  "kubectl_delete_result", "run_log_file", "ueransim_log_bytes", "raw_event_window_start"]
    try:
        with raw_path.open("w", newline="") as raw_file, runs_path.open("w", newline="") as run_file, coverage_path.open("w", newline="") as cov_file:
            raw_writer = csv.DictWriter(raw_file, fieldnames=raw_fields); raw_writer.writeheader()
            run_writer = csv.DictWriter(run_file, fieldnames=run_fields); run_writer.writeheader()
            cov_writer = csv.DictWriter(cov_file, fieldnames=["condition", "concurrent_ues", "window_started_utc", "mtls_requests", "plaintext_requests", "identified_requests", "coverage_pct", "per_nf_json"]); cov_writer.writeheader()
            raw_file.flush(); run_file.flush(); cov_file.flush()
            for condition in CONDITIONS:
                print(f"\n=== Kondisi {condition} ===", flush=True)
                base.set_condition(condition)
                for load in loads:
                    print(f"-- {load} UE: warm-up (tidak dihitung) --", flush=True)
                    base.set_ue_count(load)
                    base.successful_warmup(load)
                    point_start = iso()
                    for run in range(1, args.repetitions + 1):
                        rows, diag, _ = collect_attach(condition, load, run, out)
                        raw_writer.writerows(rows); run_writer.writerow(diag)
                        raw_file.flush(); run_file.flush()
                        count = diag["successful_ues"]
                        print(f"   run {run:02d}/{args.repetitions}: {count}/{load} attach; "
                              f"podReady={diag['new_pod_ready_after_attach']}; "
                              f"restarts={diag['new_pod_restart_count_after_attach']}; "
                              f"events={diag['event_count']}", flush=True)
                    capture_envoy(condition, load, point_start, out, cov_writer, cov_file)
    finally:
        try:
            print("Memulihkan kondisi SBI mTLS PERMISSIVE dan 2 UE...", flush=True)
            base.set_condition("sbi_mtls_permissive")
            base.set_ue_count(2)
        except Exception as exc:
            print(f"PERINGATAN: pemulihan konfigurasi gagal: {exc}", flush=True)
    print(f"\nKampanye selesai. Raw={raw_path}; run diagnostics={runs_path}; coverage={coverage_path}", flush=True)


if __name__ == "__main__":
    main()
