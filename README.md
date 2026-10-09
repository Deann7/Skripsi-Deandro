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

## Pilot mitigasi variasi latency on-prem

`run_variance_mitigation.py` menguji 2 UE, lima run per kondisi keamanan,
untuk tiga perlakuan host: kondisi awal, penghentian service update/indexing
non-esensial, dan tambahan governor CPU `performance`. NF dikonfigurasi pada
batas pergantian keamanan; setiap run terukur hanya merekreasi pod UE.
Governor dan service selalu dipulihkan; kernel/CPU isolation/IRQ affinity tidak
berubah. Trace CPU host dan resource CRI simulator melengkapi log UE/core,
resource NF/sidecar, event Kubernetes, serta status restart/Ready per run.

Jalankan dari direktori project memakai folder hasil baru:

```bash
sudo env KUBECONFIG=/home/dean/.kube/config python3 scripts/run_variance_mitigation.py \
  --output-dir results/variance_mitigation_TANGGAL_JAM --repetitions 5
python3 scripts/analyze_variance_mitigation.py results/variance_mitigation_TANGGAL_JAM
```

Ringkasan yang dibaca adalah `hasil_utama.csv`; `run_level.csv` mempertahankan
run sebagai unit analisis. Lima run adalah pilot, sehingga p95 dan SD belum
presisi dan perbedaan antarperlakuan tidak otomatis membuktikan penyebab.
Kampanye berhenti jika attach, kesiapan core, atau pengukuran resource gagal.

Node lokal tetap mengiklankan `192.168.1.30`. Jika Wi-Fi berubah, helper
`ensure_onprem_node_address.py --apply` memasang IP yang hilang pada loopback,
tanpa restart K3s atau pemutusan Wi-Fi. Runner memanggil helper ini setelah
memastikan konteks adalah cluster K3s lokal yang tepat. Alias hanya bertahan
sampai reboot; pertahankan selama host tidak memiliki IP node pada interface
lain. Ini pemulihan konektivitas kontrol cluster, bukan perlakuan latency.

Pemulihan host manual jika proses terputus:

```bash
sudo python3 scripts/restore_variance_host.py \
  results/variance_mitigation_TANGGAL_JAM/treatment_state.json
```
