# Trade-Off Kinerja dan Keamanan Zero Trust Berbasis Mutual TLS pada 5G Core Service-Based Architecture

Studi Komparatif Azure Kubernetes Service (AKS) dan Kubernetes On-Premises.

Skripsi — Deandro. Pembimbing: Dr. Ruki Harwahyu.

## Struktur Repo

```
configs/    Helm values live-export tiap tahap (reproducibility)
scripts/    Script pengukuran otomatis (latency, dst.)
results/    Data mentah hasil pengukuran (CSV + log)
reports/    Laporan tertulis per tahap eksperimen
```

## Rencana Eksperimen (4 Tahap)

1. **Tahap 1** — Baseline on-prem K8s tanpa Zero Trust (Open5GS + UERANSIM + pipeline metrik).
2. **Tahap 2** — Tambah Istio strict mTLS di cluster on-prem yang sama.
3. **Tahap 3** — Replikasi stack identik ke Azure Kubernetes Service (AKS).
4. **Tahap 4** — Sweep beban UE untuk uji hipotesis crossover / tail-latency (p95/p99).

## Stack

- **Orkestrasi**: k3s v1.36.3+k3s1 (single-node control-plane, bare-metal dual boot)
- **5G Core**: Open5GS (Helm chart `gradiant/open5gs` v2.2.0, app v2.7.0) — 5G Standalone (SA) only
- **gNB + UE Simulator**: UERANSIM v3.2.6 (Helm chart `gradiant/ueransim-gnb` v0.2.6), RF-simulation mode
- **Monitoring**: kube-prometheus-stack (Prometheus + Grafana + kube-state-metrics + node-exporter)

## Status

Tahap 1 (baseline, bare-metal), Tahap 2 (Istio mTLS on-prem, mode PERMISSIVE), dan Tahap 3 (replikasi ke AKS) selesai — lihat [reports/tahap1-baseline.md](reports/tahap1-baseline.md), [reports/tahap2-mtls.md](reports/tahap2-mtls.md), dan status eksekusi Tahap 3 di [reports/tahap3-aks-plan.md](reports/tahap3-aks-plan.md) (laporan naratif lengkap Tahap 3 menyusul).

Overhead attach total mTLS PERMISSIVE: **+193.8%** on-prem, **+195.1%** AKS (keduanya signifikan secara statistik, Mann-Whitney U p≈0, effect size maksimum) — overhead relatif konsisten lintas platform. STRICT mTLS gagal identik di kedua platform karena keterbatasan arsitektur service discovery Open5GS (pod IP langsung, tidak kompatibel dengan STRICT). Tahap 4 (sweep beban UE) berikutnya.
