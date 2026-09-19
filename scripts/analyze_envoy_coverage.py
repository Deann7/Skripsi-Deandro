#!/usr/bin/env python3
"""
Hitung Security Coverage: persentase permintaan SBI yang benar-benar
ter-mTLS (upstream cluster bernama, "outbound|...") dibanding yang jatuh ke
PassthroughCluster (plaintext, tidak ter-mTLS), dari access log Envoy
sidecar NF SBI.

Cara pakai:
    1. Ambil access log tiap sidecar istio-proxy NF SBI selama jendela waktu
       yang SAMA dengan pengukuran latensi/throughput Tahap 2 atau Tahap 3
       (supaya representatif, bukan idle traffic). Contoh, untuk tiap NF:

           kubectl logs -n open5gs deploy/open5gs-amf -c istio-proxy \
               --since=5m > logs/amf.log
           kubectl logs -n open5gs deploy/open5gs-scp -c istio-proxy \
               --since=5m > logs/scp.log
           # ulangi untuk ausf, bsf, nrf, nssf, pcf, smf, udm, udr

       (jalankan --since=5m ini SEGERA setelah selesai satu sesi pengukuran
       attach latency, supaya jendela waktunya tumpang-tindih dengan Tabel
       5.1/5.2 -- lihat catatan implementasi di Bab 3.7 naskah.)

    2. python3 scripts/analyze_envoy_coverage.py logs/*.log

Format access log yang diasumsikan: default Istio/Envoy access log, field
upstream_cluster ditulis di antara tanda kutip request_id dan alamat lokal
upstream, berbentuk salah satu dari:
    - "outbound|<port>||<service>.<namespace>.svc.cluster.local"  -> ter-mTLS
    - "PassthroughCluster" atau "BlackHoleCluster"                 -> plaintext
    - "InboundPassthroughCluster..."                               -> plaintext (inbound)
Baris yang tidak mengandung salah satu token ini diabaikan (bukan trafik SBI
yang relevan, misal health check probe internal Envoy).
"""
import re
import sys
from collections import Counter, defaultdict

NAMED_CLUSTER_RE = re.compile(r'\boutbound\|\d+\|\|([^\s"]+)')
PASSTHROUGH_RE = re.compile(r'\b(PassthroughCluster|BlackHoleCluster|InboundPassthroughCluster\S*)\b')


def classify_line(line):
    m = NAMED_CLUSTER_RE.search(line)
    if m:
        return "mtls", m.group(1)
    m = PASSTHROUGH_RE.search(line)
    if m:
        return "plaintext", m.group(1)
    return None, None


def main():
    files = sys.argv[1:]
    if not files:
        print("Usage: python3 analyze_envoy_coverage.py <log_file> [log_file ...]")
        print("(biasanya logs/*.log hasil `kubectl logs ... -c istio-proxy`)")
        sys.exit(1)

    counts = Counter()
    by_destination = defaultdict(Counter)

    for path in files:
        nf_name = path.split("/")[-1].replace(".log", "")
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                kind, dest = classify_line(line)
                if kind is None:
                    continue
                counts[kind] += 1
                by_destination[nf_name][kind] += 1

    total = counts["mtls"] + counts["plaintext"]
    if total == 0:
        print("Tidak ada baris yang cocok (mtls/plaintext) di file yang diberikan.")
        print("Cek format log -- mungkin bukan access log Envoy default, atau file kosong.")
        sys.exit(1)

    coverage_pct = 100.0 * counts["mtls"] / total

    print("=== Ringkasan Security Coverage (semua file) ===")
    print(f"Total permintaan SBI teridentifikasi : {total}")
    print(f"  - ter-mTLS (named cluster)          : {counts['mtls']}")
    print(f"  - plaintext (PassthroughCluster)     : {counts['plaintext']}")
    print(f"Security Coverage Ratio               : {coverage_pct:.1f}%")
    print()
    print("=== Rincian per NF (pod sumber log) ===")
    for nf_name, c in sorted(by_destination.items()):
        sub_total = c["mtls"] + c["plaintext"]
        pct = 100.0 * c["mtls"] / sub_total if sub_total else 0.0
        print(f"{nf_name:10s}  mtls={c['mtls']:5d}  plaintext={c['plaintext']:5d}  coverage={pct:5.1f}%")
    print()
    print("Salin baris 'Security Coverage Ratio' di atas ke Tabel 3.2 (baris (a), "
          "kolom Sumbu Cakupan Keamanan) pada Bab 3, gantikan placeholder "
          "'[Dihitung dari access log Envoy Tahap 2/3 -- lihat Catatan Implementasi]'.")


if __name__ == "__main__":
    main()
