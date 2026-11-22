#!/usr/bin/env python3
"""
Ukur throughput data-plane UE (via tunnel uesimtun0) terhadap iperf3 server
di namespace open5gs. Dijalankan N_ITER kali per kondisi (no-ZT / mTLS),
label kondisi dicatat manual lewat argumen CLI.

Prasyarat: iperf3-server pod+service sudah dideploy di namespace open5gs, dan
UE (ueransim-gnb-ues) sudah attach (PDU session established, TUN interface up).

Contoh:
    python3 measure_throughput.py 10 no-zt
    python3 measure_throughput.py 10 mtls
"""
import subprocess
import sys
import csv
import json
import time
from datetime import datetime

NAMESPACE = "open5gs"
UE_LABEL = "app.kubernetes.io/name=ueransim-gnb,app.kubernetes.io/component=ues"
DURATION_S = 10
N_ITER = int(sys.argv[1]) if len(sys.argv) > 1 else 10
LABEL = sys.argv[2] if len(sys.argv) > 2 else "unlabeled"
OUT_CSV = f"/home/dean/skripsi/results/throughput_{LABEL}.csv"


def get_pod_name():
    out = subprocess.check_output(
        ["kubectl", "get", "pods", "-n", NAMESPACE, "-l", UE_LABEL,
         "-o", "jsonpath={.items[0].metadata.name}"]
    ).decode().strip()
    return out


def get_iperf_server_ip():
    return subprocess.check_output(
        ["kubectl", "get", "pod", "iperf3-server", "-n", NAMESPACE,
         "-o", "jsonpath={.status.podIP}"]
    ).decode().strip()


def get_ue_tun_ip(pod):
    out = subprocess.check_output(
        ["kubectl", "exec", "-n", NAMESPACE, pod, "--",
         "ip", "-4", "-o", "addr", "show", "uesimtun0"]
    ).decode().strip()
    # contoh baris: "3: uesimtun0 ... inet 10.45.0.22/32 ..."
    return out.split("inet ")[1].split("/")[0]


def run_iperf(pod, server_ip, tun_ip):
    result = subprocess.run(
        ["kubectl", "exec", "-n", NAMESPACE, pod, "--",
         "iperf3", "-c", server_ip, "-B", tun_ip, "-t", str(DURATION_S), "-J"],
        capture_output=True, text=True, timeout=DURATION_S + 15
    )
    if result.returncode != 0:
        return None
    data = json.loads(result.stdout)
    return {
        "mbps_sent": data["end"]["sum_sent"]["bits_per_second"] / 1e6,
        "mbps_received": data["end"]["sum_received"]["bits_per_second"] / 1e6,
        "retransmits": data["end"]["sum_sent"].get("retransmits", 0),
    }


def main():
    pod = get_pod_name()
    server_ip = get_iperf_server_ip()
    tun_ip = get_ue_tun_ip(pod)
    print(f"UE pod: {pod}, tun IP: {tun_ip}, iperf3 server: {server_ip}")
    print(f"kondisi: {LABEL}, {N_ITER} iterasi x {DURATION_S}s")
    rows = []
    for i in range(1, N_ITER + 1):
        print(f"[{i}/{N_ITER}] iperf3 test ...")
        res = run_iperf(pod, server_ip, tun_ip)
        if res is None:
            print("    GAGAL, skip")
            continue
        print(f"    sent={res['mbps_sent']:.2f} Mbps received={res['mbps_received']:.2f} Mbps "
              f"retransmits={res['retransmits']}")
        rows.append([i, LABEL, round(res["mbps_sent"], 2), round(res["mbps_received"], 2), res["retransmits"]])
        time.sleep(2)

    with open(OUT_CSV, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["iteration", "kondisi", "mbps_sent", "mbps_received", "retransmits"])
        w.writerows(rows)
    print(f"\nCSV tersimpan: {OUT_CSV} ({len(rows)} baris)")

    if rows:
        received = [r[3] for r in rows]
        mean = sum(received) / len(received)
        print(f"\nRata-rata throughput received: {mean:.2f} Mbps (n={len(received)})")


if __name__ == "__main__":
    main()
