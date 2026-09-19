#!/usr/bin/env python3
"""
Ukur CPU/RAM per pod (namespace open5gs) selama window pengukuran, via
Prometheus HTTP API, pada AKS (Tahap 3). Menjalankan N_ITER siklus attach
(measure_attach_latency style, versi ringan) untuk menghasilkan beban
representatif, lalu query rata-rata CPU/RAM selama window tsb.

Prasyarat: `kubectl port-forward -n monitoring svc/kube-prometheus-stack-prometheus 9090:9090`
harus jalan di terminal terpisah SEBELUM menjalankan script ini.

Contoh:
    python3 measure_resource_usage_aks.py 10 no-zt
    python3 measure_resource_usage_aks.py 10 mtls
"""
import subprocess
import sys
import time
import json
import urllib.request
import urllib.parse

NAMESPACE = "open5gs"
UE_LABEL = "app.kubernetes.io/component=ues"
N_ITER = int(sys.argv[1]) if len(sys.argv) > 1 else 10
LABEL = sys.argv[2] if len(sys.argv) > 2 else "unlabeled"
PROM_URL = "http://localhost:9090"


def prom_query(query, at_time):
    params = urllib.parse.urlencode({"query": query, "time": at_time})
    with urllib.request.urlopen(f"{PROM_URL}/api/v1/query?{params}", timeout=10) as r:
        return json.loads(r.read())["data"]["result"]


def generate_load():
    print(f"Membangkitkan beban: {N_ITER} restart siklus UE ...")
    for i in range(1, N_ITER + 1):
        subprocess.run(["kubectl", "delete", "pod", "-n", NAMESPACE, "-l", UE_LABEL, "--wait=false"],
                        check=True, stdout=subprocess.DEVNULL)
        time.sleep(4)
        print(f"  [{i}/{N_ITER}] restart triggered")


def main():
    start = int(time.time())
    generate_load()
    end = int(time.time())
    window = end - start
    print(f"\nWindow pengukuran: {start} - {end} ({window}s)")

    cpu = prom_query(
        f'avg_over_time(rate(container_cpu_usage_seconds_total{{namespace="{NAMESPACE}",container!="",container!="POD"}}[30s])[{window}s:15s])',
        end)
    mem = prom_query(
        f'avg_over_time(container_memory_working_set_bytes{{namespace="{NAMESPACE}",container!="",container!="POD"}}[{window}s])',
        end)

    print(f"\n=== Hasil ({LABEL}) ===")
    print(f"{'POD':42s} {'CONTAINER':18s} {'CPU (millicore)':>16s} {'RAM (MiB)':>12s}")
    cpu_map = {(r["metric"].get("pod", "?"), r["metric"].get("container", "?")): float(r["value"][1]) * 1000
               for r in cpu}
    mem_map = {(r["metric"].get("pod", "?"), r["metric"].get("container", "?")): float(r["value"][1]) / 1024 / 1024
               for r in mem}
    keys = sorted(set(cpu_map) | set(mem_map))
    for k in keys:
        pod, cont = k
        print(f"{pod:42s} {cont:18s} {cpu_map.get(k, 0):16.2f} {mem_map.get(k, 0):12.2f}")

    out_path = f"/home/dean/skripsi/results/resource_usage_aks_{LABEL}.json"
    with open(out_path, "w") as f:
        json.dump({"label": LABEL, "start": start, "end": end, "cpu": cpu, "mem": mem}, f, indent=2)
    print(f"\nRaw data tersimpan: {out_path}")


if __name__ == "__main__":
    main()
