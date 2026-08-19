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

- **Orkestrasi**: k3s v1.36.3+k3s1 (single-node control-plane, bare-metal dual boot — sebelumnya VM, lihat catatan di bawah)
- **5G Core**: Open5GS (Helm chart `gradiant/open5gs` v2.2.0, app v2.7.0) — 5G Standalone (SA) only
- **gNB + UE Simulator**: UERANSIM v3.2.6 (Helm chart `gradiant/ueransim-gnb` v0.2.6), RF-simulation mode
- **Monitoring**: kube-prometheus-stack (Prometheus + Grafana + kube-state-metrics + node-exporter)

## Catatan Environment

Eksperimen awalnya dijalankan di atas VM (6 vCPU/9.5GB). Host dikonfigurasi ulang menjadi dual boot (k3s bare-metal langsung di OS), sehingga Tahap 1 diulang penuh di environment baru agar seluruh tahap konsisten dijalankan di host yang sama. Lihat [reports/tahap1-baseline.md § 0](reports/tahap1-baseline.md#0-perubahan-environment--migrasi-vm--bare-metal-dual-boot) untuk detail dan [reports/tahap1-baseline-vm-archive.md](reports/tahap1-baseline-vm-archive.md) untuk data VM lama (arsip, tidak dipakai sebagai pembanding aktif).

## Status

Tahap 1 (baseline, bare-metal) dan Tahap 2 (Istio mTLS, mode PERMISSIVE) selesai — lihat [reports/tahap1-baseline.md](reports/tahap1-baseline.md) dan [reports/tahap2-mtls.md](reports/tahap2-mtls.md). Overhead attach total: +193.8% (mean), signifikan secara statistik (Mann-Whitney U, p≈0). Tahap 3 (replikasi ke AKS) berikutnya.
