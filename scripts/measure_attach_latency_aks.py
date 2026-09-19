#!/usr/bin/env python3
"""
Ukur latency Registration & PDU Session Establishment (Tahap 3 - AKS).
Restart UE pod tiap iterasi -> parse timestamp NAS event dari log UERANSIM -> p50/p95/p99.

Contoh:
    python3 measure_attach_latency_aks.py 10 no-zt
    python3 measure_attach_latency_aks.py 10 mtls
"""
import subprocess
import re
import time
import csv
import sys
import statistics
from datetime import datetime

NAMESPACE = "open5gs"
LABEL_SELECTOR = "app.kubernetes.io/name=ueransim-gnb,app.kubernetes.io/component=ues"
N_ITER = int(sys.argv[1]) if len(sys.argv) > 1 else 10
COND_LABEL = sys.argv[2] if len(sys.argv) > 2 else "unlabeled"
OUT_CSV = f"/home/dean/skripsi/results/attach_latency_aks_{COND_LABEL}.csv"
IMSIS = {"999700000000001", "999700000000002"}

TS_RE = re.compile(r'^\[(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d{3})\] \[(\d+)\|(\w+)\] \[\w+\] (.+)$')


def get_pod_name():
    out = subprocess.check_output(
        ["kubectl", "get", "pods", "-n", NAMESPACE, "-l", LABEL_SELECTOR,
         "-o", "jsonpath={.items[0].metadata.name}"]
    ).decode().strip()
    return out


def parse_ts(s):
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S.%f")


def wait_pod_ready(old_name, timeout=90):
    deadline = time.time() + timeout
    while time.time() < deadline:
        out = subprocess.check_output(
            ["kubectl", "get", "pods", "-n", NAMESPACE, "-l", LABEL_SELECTOR,
             "-o", "jsonpath={.items[0].metadata.name} {.items[0].status.phase} "
                   "{.items[0].status.containerStatuses[0].ready}"]
        ).decode().split()
        if len(out) == 3:
            name, phase, ready = out
            if name != old_name and phase == "Running" and ready == "true":
                return name
        time.sleep(1)
    raise TimeoutError("pod tidak ready dalam waktu")


def collect_events(pod_name, timeout=60):
    deadline = time.time() + timeout
    events = {}
    done_imsis = set()
    proc = subprocess.Popen(
        ["kubectl", "logs", "-n", NAMESPACE, pod_name, "-f"],
        stdout=subprocess.PIPE, text=True
    )
    try:
        while time.time() < deadline and done_imsis < IMSIS:
            line = proc.stdout.readline()
            if not line:
                if proc.poll() is not None:
                    break
                continue
            m = TS_RE.match(line.strip())
            if not m:
                continue
            ts_str, imsi, layer, msg = m.groups()
            if imsi not in IMSIS:
                continue
            ts = parse_ts(ts_str)
            ev = events.setdefault(imsi, {})
            if "Sending RRC Setup Request" in msg and "t_rrc" not in ev:
                ev["t_rrc"] = ts
            elif "Initial Registration is successful" in msg and "t_reg_ok" not in ev:
                ev["t_reg_ok"] = ts
            elif "Sending PDU Session Establishment Request" in msg and "t_pdu_req" not in ev:
                ev["t_pdu_req"] = ts
            elif "PDU Session establishment is successful" in msg and "t_pdu_ok" not in ev:
                ev["t_pdu_ok"] = ts
                done_imsis.add(imsi)
    finally:
        proc.terminate()
        proc.wait(timeout=5)
    return events


def percentile(vals_sorted, p):
    n = len(vals_sorted)
    if n == 0:
        return None
    idx = min(int(round(p * (n - 1))), n - 1)
    return vals_sorted[idx]


def main():
    rows = []
    pod = get_pod_name()
    print(f"pod awal: {pod}")
    for i in range(1, N_ITER + 1):
        print(f"[{i}/{N_ITER}] restart pod {pod} ...")
        subprocess.run(["kubectl", "delete", "pod", "-n", NAMESPACE, pod, "--wait=false"],
                        check=True, stdout=subprocess.DEVNULL)
        try:
            new_pod = wait_pod_ready(pod)
            events = collect_events(new_pod)
        except TimeoutError as e:
            print(f"    SKIP iterasi {i}: {e}")
            pod = get_pod_name()
            continue

        for imsi, ev in events.items():
            if all(k in ev for k in ("t_rrc", "t_reg_ok", "t_pdu_req", "t_pdu_ok")):
                reg_ms = (ev["t_reg_ok"] - ev["t_rrc"]).total_seconds() * 1000
                pdu_ms = (ev["t_pdu_ok"] - ev["t_pdu_req"]).total_seconds() * 1000
                total_ms = (ev["t_pdu_ok"] - ev["t_rrc"]).total_seconds() * 1000
                rows.append([i, imsi, round(reg_ms, 2), round(pdu_ms, 2), round(total_ms, 2)])
                print(f"    imsi {imsi}: reg={reg_ms:.1f}ms pdu={pdu_ms:.1f}ms total={total_ms:.1f}ms")
            else:
                missing = [k for k in ("t_rrc", "t_reg_ok", "t_pdu_req", "t_pdu_ok") if k not in ev]
                print(f"    imsi {imsi}: INCOMPLETE, missing={missing}")
        pod = new_pod

    with open(OUT_CSV, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["iteration", "imsi", "reg_latency_ms", "pdu_latency_ms", "total_latency_ms"])
        w.writerows(rows)
    print(f"\nCSV tersimpan: {OUT_CSV} ({len(rows)} baris)")

    print(f"\n=== Ringkasan statistik (AKS, kondisi={COND_LABEL}) ===")
    for col_name, idx in [("reg_latency_ms", 2), ("pdu_latency_ms", 3), ("total_latency_ms", 4)]:
        vals = sorted(r[idx] for r in rows)
        n = len(vals)
        if n == 0:
            print(f"{col_name}: tidak ada data")
            continue
        mean = statistics.mean(vals)
        p50 = percentile(vals, 0.50)
        p95 = percentile(vals, 0.95)
        p99 = percentile(vals, 0.99)
        print(f"{col_name}: n={n} mean={mean:.2f}ms p50={p50:.2f}ms "
              f"p95={p95:.2f}ms p99={p99:.2f}ms min={vals[0]:.2f}ms max={vals[-1]:.2f}ms")


if __name__ == "__main__":
    main()
