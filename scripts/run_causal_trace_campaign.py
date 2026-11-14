#!/usr/bin/env python3
"""Causal-trace campaign for on-prem Open5GS/UERANSIM, preserving old results."""
import argparse
import csv
import json
import os
import re
import signal
import statistics
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import run_onprem_load_sweep as base
import run_onprem_diagnostic_campaign as diagnostic

NAMESPACE = "open5gs"
FILTER = "sctp port 38412 or tcp port 7777 or udp port 2152 or udp port 4997"
PERF_EVENTS = [
    "sched:sched_switch", "sched:sched_wakeup", "irq:irq_handler_entry",
    "irq:irq_handler_exit", "irq:softirq_entry", "irq:softirq_exit",
    "sched:sched_migrate_task",
]


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def command(args, timeout=45, check=True):
    p = subprocess.run(args, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    if check and p.returncode:
        raise RuntimeError(f"{args!r} failed ({p.returncode}): {p.stderr.strip()}")
    return p.stdout, p.stderr, p.returncode


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")


def append_csv(path, rows):
    if not rows:
        return
    exists = path.exists()
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        if not exists:
            w.writeheader()
        w.writerows(rows)
        f.flush()


def all_pods_snapshot():
    return json.loads(base.kubectl("get", "pods", "-A", "-o", "json"))["items"]


def core_status():
    items = json.loads(base.kubectl("-n", NAMESPACE, "get", "pods", "-o", "json"))["items"]
    result = {}
    for pod in items:
        name = pod["metadata"]["name"]
        if pod["metadata"].get("deletionTimestamp"):
            continue
        if not (name.startswith("open5gs-") or (name.startswith("ueransim-gnb-") and "ues" not in name)):
            continue
        containers = pod.get("status", {}).get("containerStatuses", [])
        result[name] = {"ready": pod.get("status", {}).get("phase") == "Running" and bool(containers)
                        and all(c.get("ready") for c in containers),
                        "restarts": {c["name"]: c.get("restartCount", 0) for c in containers}}
    return result


def ready_check():
    nodes = json.loads(base.kubectl("get", "nodes", "-o", "json"))["items"]
    if not nodes or not all(any(c.get("type") == "Ready" and c.get("status") == "True"
                                for c in n.get("status", {}).get("conditions", [])) for n in nodes):
        raise RuntimeError("Node Kubernetes tidak Ready")
    # A UE pod can briefly report NotReady just after its attach process ends.
    # Retain the strict all-pod check while allowing transient readiness to settle.
    deadline = time.monotonic() + 60
    bad = []
    while True:
        bad = []
        for p in all_pods_snapshot():
            if p.get("metadata", {}).get("deletionTimestamp"):
                continue
            # Subscriber provisioning is a one-shot Kubernetes Job. Its pod
            # correctly ends in Succeeded and is not an active service pod.
            if p.get("status", {}).get("phase") == "Succeeded":
                continue
            statuses = p.get("status", {}).get("containerStatuses", [])
            if p.get("status", {}).get("phase") != "Running" or not statuses or not all(c.get("ready") for c in statuses):
                bad.append(f"{p['metadata']['namespace']}/{p['metadata']['name']}")
        if not bad or time.monotonic() >= deadline:
            break
        time.sleep(2)
    if bad:
        raise RuntimeError("Pod belum seluruhnya Ready: " + ", ".join(bad))
    base.validate_cluster()
    metrics = base.kubectl("top", "nodes", check=False)
    if "error:" in metrics.lower():
        raise RuntimeError("Metrics API tidak tersedia: " + metrics.strip())
    gnb = base.kubectl("-n", NAMESPACE, "get", "pods", "-l", "app.kubernetes.io/component=gnb", "-o", "json")
    candidates = [p for p in json.loads(gnb)["items"] if "ues" not in p["metadata"]["name"]]
    if len(candidates) != 1:
        raise RuntimeError("Tidak ditemukan satu pod gNB yang aktif")
    name = candidates[0]["metadata"]["name"]
    text = base.kubectl("-n", NAMESPACE, "logs", name, "-c", "gnodeb", "--timestamps=true", check=False)
    if "NG Setup procedure is successful" not in text or "SCTP connection established" not in text:
        raise RuntimeError("Log gNB belum membuktikan SCTP/NG Setup ke AMF")
    return {"node": nodes, "pods_ready": True, "metrics_api": metrics.strip(),
            "gnb_pod": name, "sctp_ng_setup_log_verified": True, "checked_at_utc": utc()}


def cpu_cgroup_snapshot():
    """Read cgroup-v2 counters by CRI container ID; root is required."""
    cgroups = {}
    root = Path("/sys/fs/cgroup/kubepods.slice")
    for scope in root.rglob("cri-containerd-*.scope"):
        container_id = scope.name.removeprefix("cri-containerd-").removesuffix(".scope")
        cgroups[container_id] = scope
    pods = json.loads(base.kubectl("-n", NAMESPACE, "get", "pods", "-o", "json"))["items"]
    rows = []
    for pod in pods:
        pod_name = pod["metadata"]["name"]
        for status in pod.get("status", {}).get("containerStatuses", []):
            container_id = status.get("containerID", "").split("://")[-1]
            scope = cgroups.get(container_id)
            row = {"pod": pod_name, "container": status.get("name", ""), "container_id": container_id,
                   "cgroup": str(scope) if scope else "", "ready": status.get("ready"),
                   "restart_count": status.get("restartCount", "")}
            if scope and scope.is_dir():
                try:
                    stats = dict(line.split() for line in (scope / "cpu.stat").read_text().splitlines())
                    row.update({"usage_usec": int(stats.get("usage_usec", 0)),
                                "nr_periods": int(stats.get("nr_periods", 0)),
                                "nr_throttled": int(stats.get("nr_throttled", 0)),
                                "throttled_usec": int(stats.get("throttled_usec", 0)),
                                "memory_current_bytes": int((scope / "memory.current").read_text().strip()),
                                "cpu_max": (scope / "cpu.max").read_text().strip()})
                    row["memory_max"] = (scope / "memory.max").read_text().strip()
                except (OSError, ValueError):
                    row["read_error"] = "cgroup counters unavailable"
            else:
                row["read_error"] = "container cgroup not found"
            rows.append(row)
    return rows


def write_host_snapshot(path):
    files = ["/proc/interrupts", "/proc/softirqs", "/proc/pressure/cpu", "/proc/pressure/memory", "/proc/stat"]
    with path.open("w", encoding="utf-8") as f:
        f.write(f"captured_at_utc={utc()}\n")
        for name in files:
            f.write(f"\n===== {name} =====\n")
            f.write(Path(name).read_text())


def start_host_sampler(path, active):
    stop = threading.Event()

    def sample():
        previous = None
        fields = ["timestamp_utc", "run_id", "cpu_busy_pct", "cpu_iowait_pct", "interrupts_total",
                  "softirqs_total", "context_switches", "runnable_processes", "cpu_psi_some_avg10",
                  "mem_available_kib", "mean_cpu_frequency_khz"]
        append = path.exists()
        with path.open("a" if append else "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            if not append:
                writer.writeheader()
            while not stop.is_set():
                lines = Path("/proc/stat").read_text().splitlines()
                cpu = list(map(int, lines[0].split()[1:9]))
                counters = {line.split()[0]: line.split()[1:] for line in lines[1:]
                            if line.startswith(("intr ", "softirq ", "ctxt ", "procs_running "))}
                busy = iowait = ""
                if previous:
                    delta = [a-b for a, b in zip(cpu, previous)]
                    total = sum(delta)
                    if total:
                        busy = round(100 * (total - delta[3] - delta[4]) / total, 3)
                        iowait = round(100 * delta[4] / total, 3)
                previous = cpu
                psi = Path("/proc/pressure/cpu").read_text().splitlines()[0].split()[1].split("=")[1]
                mem = next(x.split()[1] for x in Path("/proc/meminfo").read_text().splitlines() if x.startswith("MemAvailable:"))
                freqs = []
                for item in Path("/sys/devices/system/cpu").glob("cpu[0-9]*/cpufreq/scaling_cur_freq"):
                    try: freqs.append(int(item.read_text()))
                    except (OSError, ValueError): pass
                writer.writerow({"timestamp_utc": utc(), "run_id": active.get("run_id", "idle"),
                                 "cpu_busy_pct": busy, "cpu_iowait_pct": iowait,
                                 "interrupts_total": counters.get("intr", [""])[0],
                                 "softirqs_total": counters.get("softirq", [""])[0],
                                 "context_switches": counters.get("ctxt", [""])[0],
                                 "runnable_processes": counters.get("procs_running", [""])[0],
                                 "cpu_psi_some_avg10": psi, "mem_available_kib": mem,
                                 "mean_cpu_frequency_khz": round(sum(freqs)/len(freqs), 1) if freqs else ""})
                f.flush(); stop.wait(0.25)
    thread = threading.Thread(target=sample, daemon=True); thread.start()
    return stop, thread


def start_capture(run_dir, run_id):
    pcap = run_dir / f"{run_id}.pcap"
    tcp_log = (run_dir / f"{run_id}_tcpdump.log").open("w", encoding="utf-8")
    tcp = subprocess.Popen(["tcpdump", "-i", "any", "-nn", "-s", "256", "-U", "-w", str(pcap), FILTER],
                           stdout=subprocess.DEVNULL, stderr=tcp_log, start_new_session=True)
    time.sleep(0.4)
    if tcp.poll() is not None:
        tcp_log.close()
        raise RuntimeError(f"tcpdump berhenti saat startup; lihat {run_id}_tcpdump.log")
    perf_path = run_dir / f"{run_id}.perf.data"
    perf_log = (run_dir / f"{run_id}_perf_record.log").open("w", encoding="utf-8")
    args = ["perf", "record", "-F", "49", "-a", "-o", str(perf_path)]
    for event in PERF_EVENTS:
        args.extend(["-e", event])
    args.extend(["--", "sleep", "180"])
    perf = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=perf_log, start_new_session=True)
    time.sleep(0.6)
    if perf.poll() is not None:
        tcp.send_signal(signal.SIGINT); tcp.wait(timeout=10); tcp_log.close()
        perf_log.close()
        raise RuntimeError(f"perf berhenti saat startup; lihat {run_id}_perf_record.log")
    return {"tcp": tcp, "tcp_log": tcp_log, "pcap": pcap,
            "perf": perf, "perf_log": perf_log, "perf_path": perf_path}


def stop_capture(capture, run_dir, run_id):
    result = {}
    for label in ("tcp", "perf"):
        proc = capture[label]
        try:
            proc.send_signal(signal.SIGINT)
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill(); proc.wait(timeout=5)
        result[f"{label}_returncode"] = proc.returncode
        capture[f"{label}_log"].close()
    result["pcap_bytes"] = capture["pcap"].stat().st_size if capture["pcap"].exists() else 0
    result["perf_bytes"] = capture["perf_path"].stat().st_size if capture["perf_path"].exists() else 0
    if result["perf_bytes"]:
        text_path = run_dir / f"{run_id}_perf_script.txt"
        p = subprocess.run(["perf", "script", "-i", str(capture["perf_path"])],
                           text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=90)
        text_path.write_text(p.stdout, encoding="utf-8")
        result["perf_script_exit"] = p.returncode
        result["perf_script_file"] = text_path.name
        if p.stderr:
            (run_dir / f"{run_id}_perf_script_stderr.txt").write_text(p.stderr, encoding="utf-8")
    return result


def prefix_logs(run_dir, run_id):
    for path in list(run_dir.rglob("*")):
        if not path.is_file() or not (path.suffix == ".log" or path.name.startswith("load_sweep_diagnostic_")):
            continue
        if path.name.startswith(run_id):
            continue
        path.rename(path.with_name(f"{run_id}__{path.name}"))


def envoy_logs(condition, started, run_dir, run_id):
    if condition != "sbi_mtls_permissive":
        return []
    rows = []
    for nf in base.SIDECAR_NFS:
        text = base.kubectl("-n", NAMESPACE, "logs", f"deployment/open5gs-{nf}", "-c", "istio-proxy",
                            f"--since-time={started}", "--timestamps=true", check=False, timeout=40)
        path = run_dir / f"{run_id}__envoy_{nf}.log"
        path.write_text(text, encoding="utf-8")
        rows.append({"run_id": run_id, "nf": nf, "file": path.name, "bytes": len(text.encode()),
                     "named_cluster_events": len(base.NAMED_CLUSTER_RE.findall(text)),
                     "passthrough_events": len(base.PASSTHROUGH_RE.findall(text))})
    return rows


def run_one(out, condition, load, run, preflight=False):
    prefix = "preflight" if preflight else "run"
    run_id = f"{prefix}_{condition}_ue{load}_{run:02d}"
    run_dir = out / ("preflight" if preflight else "runs") / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    before_pods = core_status()
    before_cgroups = cpu_cgroup_snapshot()
    write_host_snapshot(run_dir / f"{run_id}_host_before.txt")
    started = utc()
    mono_started = time.monotonic_ns()
    capture = start_capture(run_dir, run_id)
    ready_at = utc()
    try:
        rows, diag, resource_rows = diagnostic.collect_attach(condition, load, run, run_dir)
    finally:
        capture_result = stop_capture(capture, run_dir, run_id)
    finished = utc()
    mono_finished = time.monotonic_ns()
    after_cgroups = cpu_cgroup_snapshot()
    write_host_snapshot(run_dir / f"{run_id}_host_after.txt")
    after_pods = core_status()
    cgroup_records = []
    before_map = {(r["pod"], r["container"], r["container_id"]): r for r in before_cgroups}
    for after in after_cgroups:
        key = (after["pod"], after["container"], after["container_id"])
        prior = before_map.get(key, {})
        record = {"run_id": run_id, "condition": condition, "concurrent_ues": load,
                  "before_pod": key[0], "container": key[1], "container_id": key[2],
                  "cgroup": after.get("cgroup", ""), "cpu_max": after.get("cpu_max", ""),
                  "nr_throttled_before": prior.get("nr_throttled", ""),
                  "nr_throttled_after": after.get("nr_throttled", ""),
                  "nr_throttled_delta": (after["nr_throttled"] - prior["nr_throttled"] if "nr_throttled" in after and "nr_throttled" in prior else ""),
                  "throttled_usec_before": prior.get("throttled_usec", ""),
                  "throttled_usec_after": after.get("throttled_usec", ""),
                  "throttled_usec_delta": (after["throttled_usec"] - prior["throttled_usec"] if "throttled_usec" in after and "throttled_usec" in prior else ""),
                  "usage_usec_delta": (after["usage_usec"] - prior["usage_usec"] if "usage_usec" in after and "usage_usec" in prior else ""),
                  "memory_current_bytes_after": after.get("memory_current_bytes", ""),
                  "restart_count_after": after.get("restart_count", ""),
                  "cgroup_error": after.get("read_error", "")}
        cgroup_records.append(record)
    (run_dir / f"{run_id}_cgroup_before.json").write_text(json.dumps(before_cgroups, indent=2), encoding="utf-8")
    (run_dir / f"{run_id}_cgroup_after.json").write_text(json.dumps(after_cgroups, indent=2), encoding="utf-8")
    append_csv(out / "cgroup_throttling_by_run.csv", cgroup_records)
    for row in rows:
        row["run_id"] = run_id
    append_csv(out / "attach_events.csv", rows)
    for row in resource_rows:
        row["run_id"] = run_id
    append_csv(out / "resource_snapshot_by_run.csv", resource_rows)
    envoy = envoy_logs(condition, started, run_dir, run_id)
    append_csv(out / "envoy_log_index.csv", envoy)
    for log in run_dir.rglob("*.log"):
        if not log.name.startswith(run_id):
            log.rename(log.with_name(f"{run_id}__{log.name}"))
    ue_log = next((str(p.relative_to(run_dir)) for p in run_dir.rglob("*.log")
                   if p.name.startswith(run_id) and f"ue{load}_run{run:02d}.log" in p.name), "")
    run_manifest = {"run_id": run_id, "condition": condition, "concurrent_ues": load,
                    "run_number": run, "preflight_only": preflight,
                    "started_at_utc": started, "capture_ready_at_utc": ready_at,
                    "finished_at_utc": finished, "start_monotonic_ns": mono_started,
                    "finish_monotonic_ns": mono_finished,
                    "elapsed_seconds": round((mono_finished-mono_started)/1e9, 6),
                    "expected_ues": diag["expected_ues"], "successful_ues": diag["successful_ues"],
                    "pod_before": before_pods, "pod_after": after_pods,
                    "capture": capture_result, "ueransim_log_file": ue_log,
                    "failure_reasons": [r["failure_reason"] for r in rows if not r["success"]],
                    "events": diag["event_reasons"]}
    prefix_logs(run_dir, run_id)
    run_manifest["application_log_files"] = [str(p.relative_to(run_dir)) for p in run_dir.rglob("*.log")]
    write_json(run_dir / f"{run_id}_manifest.json", run_manifest)
    append_csv(out / "run_registry.csv", [{k: v for k, v in run_manifest.items()
                                           if k not in ("pod_before", "pod_after", "capture", "failure_reasons", "application_log_files")} |
                                          {"capture_json": json.dumps(capture_result),
                                           "failure_reasons": json.dumps(run_manifest["failure_reasons"])}])
    return rows, diag, run_manifest


def summarize(out):
    raw = [r for r in csv.DictReader((out / "attach_events.csv").open(encoding="utf-8"))
           if not r.get("run_id", "").startswith("preflight_")]
    grouped = {}
    for row in raw:
        key = (row["condition"], int(row["concurrent_ues"]), int(row["run"]))
        grouped.setdefault(key, []).append(row)
    run_rows = []
    metrics = ("registration_latency_ms", "pdu_latency_ms", "total_attach_latency_ms")
    for (condition, load, run), rows in sorted(grouped.items()):
        successful = [r for r in rows if r.get("success") == "1"]
        outrow = {"condition": condition, "concurrent_ues": load, "run": run,
                  "run_id": rows[0].get("run_id", ""), "expected_ues": len(rows),
                  "successful_ues": len(successful), "success_rate_pct": 100*len(successful)/len(rows) if rows else 0}
        for metric in metrics:
            values = sorted(float(r[metric]) for r in successful if r.get(metric))
            outrow[f"{metric}_run_median"] = statistics.median(values) if values else ""
            outrow[f"{metric}_run_p95"] = values[max(0, __import__("math").ceil(.95*len(values))-1)] if values else ""
            outrow[f"{metric}_run_max"] = max(values) if values else ""
        run_rows.append(outrow)
    with (out / "run_level.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(run_rows[0]) if run_rows else ["condition", "concurrent_ues", "run"])
        w.writeheader(); w.writerows(run_rows)
    stats = []
    for condition in sorted({r["condition"] for r in run_rows}):
        for load in sorted({r["concurrent_ues"] for r in run_rows if r["condition"] == condition}):
            subset = [r for r in run_rows if r["condition"] == condition and r["concurrent_ues"] == load]
            values_success = [r["success_rate_pct"] for r in subset]
            row = {"condition": condition, "concurrent_ues": load, "runs": len(subset),
                   "mean_run_success_pct": statistics.mean(values_success),
                   "all_ue_success_pct": 100*sum(r["successful_ues"] for r in subset)/sum(r["expected_ues"] for r in subset)}
            for metric in metrics:
                vals = [float(r[f"{metric}_run_median"]) for r in subset if r[f"{metric}_run_median"] != ""]
                p95vals = [float(r[f"{metric}_run_p95"]) for r in subset if r[f"{metric}_run_p95"] != ""]
                row[f"{metric}_median_of_run_medians"] = statistics.median(vals) if vals else ""
                row[f"{metric}_p95_of_run_medians"] = sorted(vals)[max(0, __import__("math").ceil(.95*len(vals))-1)] if vals else ""
                row[f"{metric}_sd_of_run_medians"] = statistics.stdev(vals) if len(vals) > 1 else ""
                row[f"{metric}_median_of_run_p95"] = statistics.median(p95vals) if p95vals else ""
            stats.append(row)
    with (out / "descriptive_statistics.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(stats[0]) if stats else ["condition", "concurrent_ues", "runs"])
        w.writeheader(); w.writerows(stats)
    spikes = [r for r in raw if r.get("pdu_latency_ms") and float(r["pdu_latency_ms"]) >= 200]
    with (out / "spikes_pdu_ge200ms.csv").open("w", newline="", encoding="utf-8") as f:
        fields = list(spikes[0]) if spikes else ["run_id", "condition", "concurrent_ues", "run", "imsi", "pdu_latency_ms"]
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore"); w.writeheader(); w.writerows(spikes)
    return stats, spikes


def find_spikes(out):
    raw = csv.DictReader((out / "attach_events.csv").open(encoding="utf-8"))
    return [r for r in raw if not r.get("run_id", "").startswith("preflight_")
            and r.get("pdu_latency_ms") and float(r["pdu_latency_ms"]) >= 200]


def capture_environment(out):
    artifacts = out / "artifacts"
    artifacts.mkdir(parents=True, exist_ok=True)
    commands = {
        "host_initial.txt": ["bash", "-lc", "date -u --iso-8601=ns; uname -a; lscpu; free -h; timedatectl status; systemctl list-units --type=service --state=running --no-pager; ps -eo pid,ppid,comm,pcpu,pmem,psr --sort=-pcpu | head -40; ip -brief address; ip route; ss -anap"],
        "tools_versions.txt": ["bash", "-lc", "k3s --version; kubectl version --client; tcpdump --version; perf --version; dpkg-query -W -f='${Package} ${Version}\\n' containerd 2>/dev/null || true"],
        "cpu_governor.txt": ["bash", "-lc", "for f in /sys/devices/system/cpu/cpu[0-9]*/cpufreq/scaling_governor; do printf '%s=' \"$f\"; cat \"$f\"; done"],
    }
    for name, args in commands.items():
        p = subprocess.run(args, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        (artifacts / name).write_text(f"$ {' '.join(args)}\nexit={p.returncode}\n{p.stdout}", encoding="utf-8")
    with (artifacts / "active_services.txt").open("w", encoding="utf-8") as f:
        f.write(subprocess.run(["systemctl", "list-units", "--type=service", "--state=running", "--no-pager"], text=True, capture_output=True).stdout)
    write_json(artifacts / "pods_before.json", all_pods_snapshot())
    write_json(artifacts / "preflight_status.json", ready_check())
    (artifacts / "events_before.txt").write_text(base.kubectl("get", "events", "-A", "--sort-by=.lastTimestamp", check=False), encoding="utf-8")
    return artifacts


def campaign_condition(out, condition, load, repetitions, active):
    print(f"{utc()} condition={condition} UE={load}: configure and warm up", flush=True)
    active["condition"] = condition
    active["load"] = load
    base.set_condition(condition)
    base.set_ue_count(load)
    base.successful_warmup(load)
    status = ready_check()
    if not status["sctp_ng_setup_log_verified"]:
        raise RuntimeError("gNB SCTP/NG Setup preflight gagal setelah condition switch")
    active["run_id"] = "idle"
    for run in range(1, repetitions + 1):
        active["run_id"] = f"{condition}_ue{load}_r{run:02d}"
        rows, diag, manifest = run_one(out, condition, load, run)
        print(f"{utc()} {manifest['run_id']}: attach {diag['successful_ues']}/{load}; "
              f"podReady={diag['new_pod_ready_after_attach']}; restart={diag['new_pod_restart_count_after_attach']}; "
              f"pcap={manifest['capture']['pcap_bytes']}B", flush=True)
        if not all(p.get("ready") for p in core_status().values()):
            raise RuntimeError(f"NF/gNB tidak Ready setelah {manifest['run_id']}")
        if diag["new_pod_restart_count_after_attach"] != 0 or not diag["new_pod_ready_after_attach"]:
            raise RuntimeError(f"UE pod bermasalah setelah {manifest['run_id']}")
    active["run_id"] = "idle"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--repetitions", type=int, default=10)
    parser.add_argument("--loads", default="2")
    parser.add_argument("--resume", action="store_true",
                        help="continue an existing campaign after a transient readiness-check failure")
    parser.add_argument("--resume-at-8", action="store_true",
                        help="resume after both 2-UE conditions are complete; run only the missing 8-UE pairs")
    args = parser.parse_args()
    if os.geteuid() != 0:
        raise SystemExit("Jalankan dari sesi administratif karena tcpdump/perf/cgroup memerlukan root")
    if args.repetitions != 10:
        raise SystemExit("Kampanye sesuai protokol ini menggunakan 10 run per kondisi dan beban")
    loads = [int(x) for x in args.loads.split(",")]
    if loads != [2] and loads != [2, 8]:
        raise SystemExit("Beban yang valid: 2, atau 2,8 bila 2 UE tidak menangkap spike")
    os.environ["KUBECONFIG"] = "/home/dean/.kube/config"
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()) and not args.resume:
        raise SystemExit(f"Output directory tidak kosong; tidak menimpa data: {out}")
    if args.resume:
        if not (out / "attach_events.csv").exists() or not (out / "campaign_manifest.json").exists():
            raise SystemExit("--resume requires existing campaign manifest and attach_events.csv")
        write_json(out / "resume_manifest.json", {"resumed_at_utc": utc(), "reason": "readiness checker handled transient UE readiness and terminal subscriber Job pod",
                                                    "completed_before_resume": "baseline_no_mtls and sbi_mtls_permissive UE=2, 10 runs each",
                                                    "resume_at_8": args.resume_at_8})
    else:
        write_json(out / "campaign_manifest.json", {"campaign_started_at_utc": utc(), "host_type": "bare-metal",
                                                     "conditions": ["baseline_no_mtls", "sbi_mtls_permissive"],
                                                     "loads_requested": loads, "repetitions": args.repetitions,
                                                     "kernel_rt": False, "cpu_affinity_changed": False,
                                                     "service_treatment": "none; services kept active"})
        capture_environment(out)
    active = {"run_id": "idle"}
    active["condition"] = "sbi_mtls_permissive"
    active["load"] = 2
    stop, sampler = start_host_sampler(out / "host_timeseries.csv", active)
    status = "failed"
    final_restore = {}
    try:
        if not args.resume:
            base.set_ue_count(2)
            print(f"{utc()} Preflight attach mTLS/2 UE; excluded from measured n", flush=True)
            active["run_id"] = "preflight_sbi_mtls_permissive_ue2_01"
            rows, diag, manifest = run_one(out, "sbi_mtls_permissive", 2, 0, preflight=True)
            if diag["successful_ues"] != 2:
                raise RuntimeError("Preflight attach tidak berhasil untuk kedua UE")
            active["run_id"] = "idle"
            (out / "preflight" / "sctp_registration_preflight.txt").write_text(
                base.kubectl("-n", NAMESPACE, "logs", "deployment/ueransim-gnb", "-c", "gnodeb", "--timestamps=true", check=False), encoding="utf-8")
            campaign_condition(out, "baseline_no_mtls", 2, args.repetitions, active)
        if not args.resume_at_8:
            campaign_condition(out, "sbi_mtls_permissive", 2, args.repetitions, active)
        spikes = find_spikes(out)
        if args.resume_at_8 or not spikes:
            if not args.resume_at_8:
                print(f"{utc()} no >=200ms PDU spike at 2 UE; provisioning and continuing at 8 UE", flush=True)
                base.provision_subscribers(8)
            campaign_condition(out, "baseline_no_mtls", 8, args.repetitions, active)
            campaign_condition(out, "sbi_mtls_permissive", 8, args.repetitions, active)
        else:
            print(f"{utc()} observed {len(spikes)} PDU spike(s) >=200ms at 2 UE; stop rule met", flush=True)
        status = "completed"
    except Exception as exc:
        status = "failed"
        write_json(out / "campaign_failure.json", {"failed_at_utc": utc(), "error": str(exc)})
        print(f"{utc()} campaign failed: {exc}", flush=True)
    finally:
        active["run_id"] = "restoration"
        try:
            # Restore the working design after the measured sequence.
            current = base.kubectl("-n", NAMESPACE, "get", "deployment", base.UE_DEPLOYMENT,
                                   "-o", "jsonpath={.spec.template.spec.containers[0].args}", check=False)
            if "8" in current and "2" not in current:
                base.set_ue_count(2)
            if active.get("condition") != "sbi_mtls_permissive":
                base.set_condition("sbi_mtls_permissive")
            base.set_ue_count(2)
            final_restore = ready_check()
            final_restore["restored_attach"] = base.one_attach(2)
        except Exception as exc:
            final_restore = {"restore_error": str(exc)}
        stop.set(); sampler.join(timeout=10)
        write_json(out / "final_restore.json", final_restore)
        write_json(out / "campaign_status.json", {"status": status, "finished_at_utc": utc(),
                                                   "restoration": final_restore})
    stats, spikes = summarize(out) if (out / "attach_events.csv").exists() else ([], [])
    write_json(out / "analysis_summary.json", {"statistics": stats, "spike_count_pdu_ge200ms": len(spikes),
                                                "spikes": spikes, "run_unit": "median across UEs in each run"})
    print(f"Campaign {status}; output={out}; measured_spikes={len(spikes)}", flush=True)


if __name__ == "__main__":
    main()
