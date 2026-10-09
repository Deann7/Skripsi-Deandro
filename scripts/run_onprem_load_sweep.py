#!/usr/bin/env python3
"""Reproducible on-prem UE load sweep for the 5G Core mTLS study.

Runs 20 concurrent-UE attach trials at 1, 2, 4, 8 and 16 UEs for two
conditions: no-mTLS baseline (SBI sidecars disabled) and SBI-only mTLS with
the namespace PeerAuthentication left PERMISSIVE.  Results are written as
raw attach, resource, coverage, and aggregate CSV files.

Only the current kubectl context is used.  Verify it is the on-prem cluster
before execution; this script does not select or access AKS.
"""
import argparse
import csv
import json
import math
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

NAMESPACE = "open5gs"
UE_DEPLOYMENT = "ueransim-gnb-ues"
UE_SELECTOR = "app.kubernetes.io/name=ueransim-gnb,app.kubernetes.io/component=ues"
NF_DEPLOYMENTS = [
    "open5gs-amf", "open5gs-ausf", "open5gs-bsf", "open5gs-nrf",
    "open5gs-nssf", "open5gs-pcf", "open5gs-scp", "open5gs-smf",
    "open5gs-udm", "open5gs-udr",
]
SIDECAR_NFS = [name.removeprefix("open5gs-") for name in NF_DEPLOYMENTS]
LOAD_POINTS = [1, 2, 4, 8, 16]
# With ``nr-ue -n 1`` UERANSIM omits the IMSI prefix entirely; with two or
# more UEs it writes ``[<imsi>|<layer>]``.  Both are valid formats.
TS_RE = re.compile(r"^\[(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d{3})\] \[(?:(\d+)\|)?\w+\] \[\w+\] (.+)$")
NAMED_CLUSTER_RE = re.compile(r"\boutbound\|\d+\|\|[^\s\"]+")
PASSTHROUGH_RE = re.compile(r"\b(?:PassthroughCluster|BlackHoleCluster|InboundPassthroughCluster\S*)\b")


def cmd(args, *, input_text=None, timeout=180, check=True):
    proc = subprocess.run(args, input=input_text, text=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, timeout=timeout)
    if check and proc.returncode:
        raise RuntimeError(f"command failed ({proc.returncode}): {' '.join(args)}\n{proc.stderr}")
    return proc.stdout


def kubectl(*args, **kwargs):
    return cmd(["kubectl", *args], **kwargs)


def imsi(index):
    return f"999700000000{index:03d}"


def iso_now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def wait_rollout(deployment, timeout=180):
    kubectl("-n", NAMESPACE, "rollout", "status", f"deployment/{deployment}",
            f"--timeout={timeout}s", timeout=timeout + 15)


def validate_cluster():
    # Fail early when Wi-Fi changed and K3s advertises an unassigned local IP.
    from ensure_onprem_node_address import ensure
    ensure(apply=False)
    node_ready = kubectl("get", "nodes", "-o", "json")
    nodes = json.loads(node_ready)["items"]
    if not nodes or not any(c["type"] == "Ready" and c["status"] == "True"
                            for c in nodes[0].get("status", {}).get("conditions", [])):
        raise RuntimeError("node Kubernetes tidak Ready")
    for deployment in NF_DEPLOYMENTS + ["open5gs-mongodb", "open5gs-upf", "ueransim-gnb"]:
        wait_rollout(deployment)
    peer = json.loads(kubectl("-n", NAMESPACE, "get", "peerauthentication", "-o", "json"))
    if not any(item.get("spec", {}).get("mtls", {}).get("mode") == "PERMISSIVE"
               for item in peer.get("items", [])):
        raise RuntimeError("PeerAuthentication PERMISSIVE tidak ditemukan; eksperimen dihentikan")


def provision_subscribers(max_ue):
    commands = []
    for i in range(3, max_ue + 1):
        commands.append(
            f"open5gs-dbctl add_ue_with_slice {imsi(i)} "
            "465B5CE8B199B49FAA5F0A2EE238A6BC E8ED289DEBA952E4283B54E88E6183CA "
            "internet 1 0x111111 || true"
        )
    manifest = {
        "apiVersion": "batch/v1", "kind": "Job",
        "metadata": {"name": "load-sweep-subscribers", "namespace": NAMESPACE},
        "spec": {"backoffLimit": 0, "template": {"metadata": {"annotations": {"sidecar.istio.io/inject": "false"}},
                 "spec": {"restartPolicy": "Never", "containers": [{
                     "name": "dbctl", "image": "docker.io/gradiant/open5gs-dbctl:0.10.3",
                     "env": [{"name": "DB_URI", "value": "mongodb://open5gs-mongodb/open5gs"}],
                     "command": ["/bin/bash", "-c", " ; ".join(commands)]
                 }]}}}
    }
    kubectl("-n", NAMESPACE, "delete", "job/load-sweep-subscribers", "--ignore-not-found=true", "--wait=true")
    kubectl("apply", "-f", "-", input_text=json.dumps(manifest))
    kubectl("-n", NAMESPACE, "wait", "--for=condition=complete", "job/load-sweep-subscribers", "--timeout=180s", timeout=195)


def patch_deployment(name, patch):
    # Strategic merge knows that containers are keyed by name, so changing the
    # UE arguments does not replace its required image and security context.
    kubectl("-n", NAMESPACE, "patch", "deployment", name, "--type=strategic", "-p", json.dumps(patch))


def wait_amf_endpoint_stable(timeout=180):
    """Do not let a new gNB connect to a draining AMF (publishNotReadyAddresses).

    Kubernetes can report rollout complete while old pods still terminate.
    Wait for exactly one Ready AMF and for its NGAP endpoint to be the only
    service target before starting the simulator association.
    """
    deadline = time.monotonic() + timeout
    selector = "app.kubernetes.io/instance=open5gs,app.kubernetes.io/name=amf"
    while time.monotonic() < deadline:
        pods = json.loads(kubectl('-n', NAMESPACE, 'get', 'pods', '-l', selector, '-o', 'json'))['items']
        live = [p for p in pods if not p['metadata'].get('deletionTimestamp')]
        if len(pods) == len(live) == 1:
            pod = live[0]
            statuses = pod.get('status', {}).get('containerStatuses', [])
            if statuses and all(c.get('ready') for c in statuses):
                slices = json.loads(kubectl('-n', NAMESPACE, 'get', 'endpointslices', '-l',
                                            'kubernetes.io/service-name=open5gs-amf-ngap', '-o', 'json'))['items']
                targets = [e for item in slices for e in item.get('endpoints', [])]
                if targets and all(e.get('targetRef', {}).get('name') == pod['metadata']['name']
                                   and not e.get('conditions', {}).get('terminating', False) for e in targets):
                    return
        time.sleep(1)
    raise TimeoutError('AMF still draining or NGAP endpoints not stable; refusing gNB restart')


def set_condition(condition):
    annotation = "false" if condition == "baseline_no_mtls" else None
    for deployment in NF_DEPLOYMENTS:
        patch_deployment(deployment, {"spec": {"template": {"metadata": {"annotations": {
            "sidecar.istio.io/inject": annotation}}}}})
    for deployment in NF_DEPLOYMENTS:
        wait_rollout(deployment, timeout=240)
    # Open5GS caches NRF-discovered pod endpoints.  Restarting all workloads at
    # once can leave AMF/SCP holding an old UDR/PCF/SMF address.  Re-register
    # from NRF outward in dependency order before every condition.
    kubectl("-n", NAMESPACE, "rollout", "restart", "deployment/open5gs-nrf")
    wait_rollout("open5gs-nrf", timeout=180)
    for deployment in ("open5gs-udr", "open5gs-pcf", "open5gs-udm", "open5gs-ausf",
                       "open5gs-nssf", "open5gs-smf", "open5gs-bsf", "open5gs-scp",
                       "open5gs-amf"):
        kubectl("-n", NAMESPACE, "rollout", "restart", f"deployment/{deployment}")
        wait_rollout(deployment, timeout=180)
    wait_amf_endpoint_stable()
    # UERANSIM does not retry NG Setup after AMF disappears.  Delete the pod
    # only after AMF is fully re-registered, then wait for a fresh association.
    kubectl("-n", NAMESPACE, "delete", "pod", "-l", "app.kubernetes.io/component=gnb", "--wait=false")
    kubectl("-n", NAMESPACE, "wait", "--for=condition=Ready", "pod",
            "-l", "app.kubernetes.io/component=gnb", "--timeout=180s", timeout=195)
    time.sleep(90)


def set_ue_count(count):
    patch_deployment(UE_DEPLOYMENT, {"spec": {"template": {"spec": {"containers": [{
        "name": "ues", "args": ["ue", "-n", str(count)]
    }]}}}})
    wait_rollout(UE_DEPLOYMENT, timeout=180)


def get_ue_pod():
    data = json.loads(kubectl("-n", NAMESPACE, "get", "pods", "-l", UE_SELECTOR, "-o", "json"))
    pods = [p for p in data["items"] if p.get("status", {}).get("phase") == "Running"
            and not p["metadata"].get("deletionTimestamp")]
    if not pods:
        raise RuntimeError("pod UE Running tidak ditemukan")
    return pods[0]["metadata"]["name"]


def wait_new_ue(old_pod, timeout=120):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            pod = get_ue_pod()
            ready = kubectl("-n", NAMESPACE, "get", "pod", pod, "-o", "jsonpath={.status.containerStatuses[0].ready}").strip()
            if pod != old_pod and ready == "true":
                return pod
        except RuntimeError:
            pass
        time.sleep(1)
    raise TimeoutError("pod UE baru tidak Ready dalam 120 detik")


def parse_events(log_text, expected):
    events = {value: {} for value in expected}
    for line in log_text.splitlines():
        match = TS_RE.match(line)
        if not match:
            continue
        stamp, subscriber, message = match.groups()
        if subscriber is None and len(expected) == 1:
            subscriber = expected[0]
        if subscriber not in events:
            continue
        when = datetime.strptime(stamp, "%Y-%m-%d %H:%M:%S.%f")
        event = events[subscriber]
        if "Sending RRC Setup Request" in message and "rrc" not in event:
            event["rrc"] = when
        elif "Initial Registration is successful" in message and "registration" not in event:
            event["registration"] = when
        elif "Sending PDU Session Establishment Request" in message and "pdu_request" not in event:
            event["pdu_request"] = when
        elif "PDU Session establishment is successful" in message and "pdu_success" not in event:
            event["pdu_success"] = when
    return events


def one_attach(count, timeout=120):
    expected = [imsi(i) for i in range(1, count + 1)]
    old_pod = get_ue_pod()
    kubectl("-n", NAMESPACE, "delete", "pod", old_pod, "--wait=false")
    pod = wait_new_ue(old_pod)
    deadline = time.time() + timeout
    events = {value: {} for value in expected}
    while time.time() < deadline:
        logs = kubectl("--request-timeout=15s", "-n", NAMESPACE, "logs", pod, check=False, timeout=25)
        events = parse_events(logs, expected)
        if all("pdu_success" in event for event in events.values()):
            break
        time.sleep(1)
    rows = []
    for subscriber in expected:
        event = events[subscriber]
        needed = ("rrc", "registration", "pdu_request", "pdu_success")
        ok = all(key in event for key in needed)
        row = {"imsi": subscriber, "success": int(ok), "failure_reason": ""}
        if ok:
            row["registration_latency_ms"] = round((event["registration"] - event["rrc"]).total_seconds() * 1000, 3)
            row["pdu_latency_ms"] = round((event["pdu_success"] - event["pdu_request"]).total_seconds() * 1000, 3)
            row["total_attach_latency_ms"] = round((event["pdu_success"] - event["rrc"]).total_seconds() * 1000, 3)
        else:
            row.update({"registration_latency_ms": "", "pdu_latency_ms": "", "total_attach_latency_ms": ""})
            row["failure_reason"] = "missing_" + "_".join(key for key in needed if key not in event)
        rows.append(row)
    return rows


def parse_cpu(value):
    if value.endswith("n"):
        return float(value[:-1]) / 1_000_000
    if value.endswith("u"):
        return float(value[:-1]) / 1000
    if value.endswith("m"):
        return float(value[:-1])
    return float(value) * 1000


def parse_memory(value):
    units = {"Ki": 1 / 1024, "Mi": 1, "Gi": 1024, "K": 1 / 1024, "M": 1, "G": 1024}
    for suffix, factor in units.items():
        if value.endswith(suffix):
            return float(value[:-len(suffix)]) * factor
    return float(value) / (1024 * 1024)


def collect_resources(condition, load, run):
    output = kubectl("-n", NAMESPACE, "top", "pod", "--containers", "--no-headers", check=False)
    rows = []
    for line in output.splitlines():
        parts = line.split()
        if len(parts) != 4 or not parts[0].startswith("open5gs-"):
            continue
        try:
            rows.append({"condition": condition, "concurrent_ues": load, "run": run,
                         "collected_at_utc": iso_now(), "pod": parts[0], "container": parts[1],
                         "cpu_millicores": round(parse_cpu(parts[2]), 6), "memory_mib": round(parse_memory(parts[3]), 6)})
        except ValueError:
            continue
    if not rows:
        raise RuntimeError("Metrics API tidak menghasilkan metrik container; hasil eksperimen tidak lengkap")
    return rows


def coverage(condition, load, point_start, raw_log_writer):
    if condition != "sbi_mtls_permissive":
        return []
    mtls = plaintext = 0
    for nf in SIDECAR_NFS:
        output = kubectl("-n", NAMESPACE, "logs", f"deployment/open5gs-{nf}", "-c", "istio-proxy",
                         f"--since-time={point_start}", check=False)
        raw_log_writer.writerow({"condition": condition, "concurrent_ues": load, "nf": nf,
                                 "window_started_utc": point_start, "raw_envoy_log": output})
        mtls += len(NAMED_CLUSTER_RE.findall(output))
        plaintext += len(PASSTHROUGH_RE.findall(output))
    total = mtls + plaintext
    return [{"condition": condition, "concurrent_ues": load, "window_started_utc": point_start,
             "mtls_requests": mtls, "plaintext_requests": plaintext, "identified_sbi_requests": total,
             "mtls_coverage_pct": round(100 * mtls / total, 4) if total else "",
             "status": "ok" if total else "no_access_log_data"}]


def percentile(values, p):
    if not values:
        return ""
    values = sorted(values)
    position = (len(values) - 1) * p
    lower, upper = math.floor(position), math.ceil(position)
    if lower == upper:
        return round(values[lower], 3)
    return round(values[lower] + (values[upper] - values[lower]) * (position - lower), 3)


def summarise(raw_rows, repetitions, loads):
    output = []
    for condition in ("baseline_no_mtls", "sbi_mtls_permissive"):
        for load in loads:
            rows = [r for r in raw_rows if r["condition"] == condition and int(r["concurrent_ues"]) == load]
            successes = [float(r["total_attach_latency_ms"]) for r in rows if int(r["success"]) == 1]
            expected = repetitions * load
            output.append({"condition": condition, "concurrent_ues": load, "repetitions": repetitions,
                           "expected_ue_attaches": expected, "successful_ue_attaches": len(successes),
                           "attach_success_rate_pct": round(100 * len(successes) / expected, 4),
                           "total_attach_median_ms": percentile(successes, .5),
                           "total_attach_p95_ms": percentile(successes, .95),
                           "total_attach_mean_ms": round(sum(successes) / len(successes), 3) if successes else ""})
    return output


def successful_warmup(load):
    for attempt in range(1, 4):
        rows = one_attach(load)
        if all(row["success"] for row in rows):
            return
        print(f"   warm-up attempt {attempt}/3 belum stabil; menunggu 15 detik", flush=True)
        time.sleep(15)
    raise RuntimeError(f"warm-up {load} UE gagal tiga kali; data tidak dicatat")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repetitions", type=int, default=20)
    parser.add_argument("--loads", default=",".join(map(str, LOAD_POINTS)),
                        help="Jumlah UE konkuren, dipisahkan koma; contoh: 32 atau 1,2,4,8,16")
    parser.add_argument("--output-dir", default="/home/dean/skripsi/results")
    args = parser.parse_args()
    if args.repetitions < 1:
        raise SystemExit("--repetitions harus minimal 1")
    try:
        loads = [int(value) for value in args.loads.split(",")]
    except ValueError as exc:
        raise SystemExit("--loads harus berupa bilangan bulat dipisahkan koma") from exc
    if not loads or any(load < 1 for load in loads):
        raise SystemExit("--loads harus berisi bilangan bulat positif")
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    paths = {key: output_dir / f"load_sweep_{key}_{stamp}.csv" for key in ("raw", "resources", "coverage", "summary")}
    paths["coverage_logs"] = output_dir / f"load_sweep_envoy_logs_{stamp}.csv"
    raw_fields = ["condition", "concurrent_ues", "run", "started_at_utc", "finished_at_utc", "imsi", "success", "failure_reason", "registration_latency_ms", "pdu_latency_ms", "total_attach_latency_ms"]
    resource_fields = ["condition", "concurrent_ues", "run", "collected_at_utc", "pod", "container", "cpu_millicores", "memory_mib"]
    coverage_fields = ["condition", "concurrent_ues", "window_started_utc", "mtls_requests", "plaintext_requests", "identified_sbi_requests", "mtls_coverage_pct", "status"]
    coverage_log_fields = ["condition", "concurrent_ues", "nf", "window_started_utc", "raw_envoy_log"]
    try:
        validate_cluster()
        provision_subscribers(max(loads))
        with paths["raw"].open("w", newline="") as raw_file, paths["resources"].open("w", newline="") as resource_file, paths["coverage"].open("w", newline="") as coverage_file, paths["coverage_logs"].open("w", newline="") as coverage_logs_file:
            raw_writer, resource_writer, coverage_writer, coverage_log_writer = (csv.DictWriter(raw_file, fieldnames=raw_fields), csv.DictWriter(resource_file, fieldnames=resource_fields), csv.DictWriter(coverage_file, fieldnames=coverage_fields), csv.DictWriter(coverage_logs_file, fieldnames=coverage_log_fields))
            raw_writer.writeheader(); resource_writer.writeheader(); coverage_writer.writeheader(); coverage_log_writer.writeheader()
            raw_rows = []
            for condition in ("baseline_no_mtls", "sbi_mtls_permissive"):
                print(f"\n=== Kondisi: {condition} ===", flush=True)
                set_condition(condition)
                for load in loads:
                    print(f"-- {load} UE konkuren: warm-up", flush=True)
                    set_ue_count(load)
                    successful_warmup(load)  # warm-up excluded from analysis
                    point_start = iso_now()
                    for run in range(1, args.repetitions + 1):
                        started = iso_now()
                        rows = one_attach(load)
                        finished = iso_now()
                        for row in rows:
                            row.update({"condition": condition, "concurrent_ues": load, "run": run,
                                        "started_at_utc": started, "finished_at_utc": finished})
                            raw_writer.writerow(row)
                            raw_rows.append(row)
                        for row in collect_resources(condition, load, run):
                            resource_writer.writerow(row)
                        raw_file.flush(); resource_file.flush()
                        ok = sum(row["success"] for row in rows)
                        print(f"   run {run:02d}/{args.repetitions}: {ok}/{load} UE sukses", flush=True)
                    for row in coverage(condition, load, point_start, coverage_log_writer):
                        coverage_writer.writerow(row)
                    coverage_file.flush(); coverage_logs_file.flush()
            summary_rows = summarise(raw_rows, args.repetitions, loads)
            with paths["summary"].open("w", newline="") as summary_file:
                writer = csv.DictWriter(summary_file, fieldnames=list(summary_rows[0]))
                writer.writeheader(); writer.writerows(summary_rows)
    finally:
        # Return the experimental platform to its original 2-UE, SBI sidecar-injected state.
        try:
            set_condition("sbi_mtls_permissive")
            set_ue_count(2)
        except Exception as exc:
            print(f"WARNING: pemulihan konfigurasi gagal: {exc}", file=sys.stderr)
    print("\nCSV selesai dibuat:")
    for path in paths.values():
        print(path)


if __name__ == "__main__":
    main()
