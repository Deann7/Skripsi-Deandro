# Laporan Tahap 1 — Baseline On-Premises Kubernetes (Tanpa Zero Trust)

Tanggal eksperimen (ulang, environment baru): 19 Agustus 2026
Tanggal eksperimen awal (VM, superseded): 4–6 Agustus 2026 — lihat [`tahap1-baseline-vm-archive.md`](tahap1-baseline-vm-archive.md)

## 0. Perubahan Environment — Migrasi VM → Bare-Metal Dual Boot

Eksperimen Tahap 1 awalnya dijalankan di atas VM (6 vCPU, 9.5 GB RAM). Sebelum lanjut ke Tahap 2, laptop eksperimen dikonfigurasi ulang menjadi **dual boot** (k3s jalan langsung di atas OS host, bukan lagi di dalam VM). Karena topologi/host berubah signifikan (hilangnya overhead virtualisasi, jumlah core CPU jauh lebih banyak), **Tahap 1 diulang penuh di environment baru ini** agar seluruh perbandingan (Tahap 1 vs 2 vs 3) konsisten dijalankan di atas host yang sama. Data VM lama tetap disimpan sebagai arsip historis di [`tahap1-baseline-vm-archive.md`](tahap1-baseline-vm-archive.md), **bukan dipakai lagi sebagai baseline pembanding**.

**Perbedaan hasil sangat besar antar environment** (total attach mean: 728 ms di VM lama vs 39 ms di bare-metal baru — ~18x lebih cepat) — ini konsisten dengan hilangnya overhead virtualisasi + jauh lebih banyak core CPU tersedia, **bukan indikasi bug**. Poin ini penting ditulis eksplisit di bab metodologi skripsi supaya reviewer tidak salah paham membandingkan angka lintas dokumen.

## 1. Tujuan

Membangun baseline kinerja 5G Core Service-Based Architecture (SBA) di atas Kubernetes on-premises **tanpa** Zero Trust/mutual TLS, sebagai pembanding untuk Tahap 2 (dengan Istio strict mTLS). Baseline ini mengukur waktu UE Registration dan waktu PDU Session Establishment.

## 2. Lingkungan

| Komponen | Versi/Spesifikasi |
|---|---|
| Host | Laptop dual boot Ubuntu 22.04.5 LTS, bare-metal (bukan VM) |
| CPU | AMD Ryzen 5 5625U, 6 core / 12 thread |
| RAM | 15 GB |
| Orkestrasi | k3s v1.36.3+k3s1 (single-node) |
| Helm | 3.21.4 |
| 5G Core | Open5GS (chart `gradiant/open5gs` v2.2.0, app v2.7.0), mode 5G SA |
| gNB + UE simulator | UERANSIM v3.2.6 (chart `gradiant/ueransim-gnb` v0.2.6), RF-simulation |
| Monitoring | kube-prometheus-stack v88.1.3 (Prometheus + Grafana + kube-state-metrics + node-exporter) |

Network Functions yang di-deploy: AMF, AUSF, BSF, NRF, NSSF, PCF, SCP, SMF, UDM, UDR, UPF, MongoDB (subscriber DB), WebUI. Subscriber uji: 2 IMSI (999700000000001, 999700000000002), slice S-NSSAI SST=1 SD=0x111111, DNN `internet`.

## 3. Kendala Teknis & Resolusi

Deployment kali ini pada dasarnya mengulang resolusi yang sudah ditemukan di eksperimen VM sebelumnya (lihat arsip untuk daftar lengkap 16 kendala awal), dengan satu temuan baru:

| # | Kendala | Resolusi |
|---|---|---|
| 1 | Chart repo Helm 404 | Instalasi via OCI registry (`oci://registry-1.docker.io/gradiant/...`), chart version 2.2.0 |
| 2 | Image MongoDB hardcoded di init-container chart `open5gs-webui` (bitnami tag lama sudah dipindah ke `bitnamilegacy`) | Patch langsung `initContainers[0].image` deployment ke `bitnamilegacy/mongodb:4.4.15` |
| 3 | **[Baru]** Bug data pada `configs/open5gs-values.yaml` (live-export lama): OP key subscriber IMSI ...002 di `populate.initCommands` corrupt (`E8ED289DEBA952E4No88E6183CA`, seharusnya `E8ED289DEBA952E4283B54E88E6183CA` — sama dengan field `op` di `ueransim-gnb-values.yaml`) | Diperbaiki sebelum deploy; diverifikasi langsung ke MongoDB (`db.subscribers.find`) bahwa kedua subscriber punya `opc` yang benar sebelum menjalankan pengukuran |
| 4 | Deployment `open5gs-populate` berpotensi menghasilkan dokumen stale lintas revisi (temuan lama) | Dihapus setelah subscriber diverifikasi ter-provisioning benar |

Tidak ditemukan lagi kendala CPU jitter/readiness-probe/timing yang dominan seperti di VM lama — kemungkinan besar karena resource jauh lebih longgar (bare-metal, 12 thread vs 6 vCPU virtual).

## 4. Pipeline Pengukuran

Identik dengan eksperimen sebelumnya — lihat [`scripts/measure_attach_latency.py`](../scripts/measure_attach_latency.py). Pod UE (UERANSIM, 2 IMSI) di-restart tiap iterasi untuk memicu siklus *cold attach* penuh. Timestamp diambil dari log NAS UERANSIM (presisi milidetik). Dijalankan 30 iterasi restart (2 IMSI/iterasi = 60 sampel, **60 valid** — tidak ada sampel gagal/incomplete pada run ini).

**Catatan independensi sampel** (masih berlaku, lihat juga arsip): kedua IMSI diukur dari satu pod UERANSIM yang sama per iterasi restart, sehingga 60 baris data lebih tepat diperlakukan sebagai 30 cluster berpasangan, bukan 60 sampel i.i.d., untuk keperluan uji statistik nanti.

## 5. Hasil

Data mentah: [`results/attach_latency.csv`](../results/attach_latency.csv), log lengkap: [`results/run_log.txt`](../results/run_log.txt)

| Metrik | n | mean | p50 | p95 | p99 | min | max |
|---|---|---|---|---|---|---|---|
| Registration (ms) | 60 | 23.60 | 25.00 | 29.00 | 43.00 | 18.00 | 51.00 |
| PDU Session Establishment (ms) | 60 | 15.57 | 15.00 | 17.00 | 18.00 | 14.00 | 18.00 |
| Total attach (ms) | 60 | 39.17 | 40.00 | 47.00 | 59.00 | 32.00 | 66.00 |

Dibanding eksperimen VM lama (arsip), latency jauh lebih rendah dan **jauh lebih stabil** (rentang min-max sempit, tidak ada outlier ekstrem seperti iterasi ke-23 di run VM). Ini konsisten dengan hilangnya kontensi CPU akibat virtualisasi bertingkat serta kapasitas CPU yang jauh lebih besar di host baru.

## 6. Catatan & Limitasi

- **Baseline ini menggantikan baseline VM lama** sebagai pembanding utama untuk Tahap 2 dan seterusnya, karena keduanya dijalankan di host yang berbeda dan tidak apple-to-apple. Data VM lama disimpan untuk transparansi riwayat eksperimen, bukan untuk dibandingkan langsung.
- Independensi sampel: lihat Bagian 4 — 60 baris data adalah 30 cluster berpasangan (2 IMSI per restart event), bukan 60 sampel independen. Untuk uji statistik pembanding Tahap 1 vs Tahap 2, akan digunakan metode nonparametrik (Mann-Whitney U / bootstrap CI pada median) yang lebih toleran terhadap hal ini.
- Satu sesi pengukuran, satu host yang sama juga dipakai untuk kerja lain (bukan mesin didedikasikan khusus eksperimen) — berpotensi ada noise dari proses lain di background meski tidak teramati signifikan pada run ini (variansi kecil, tidak ada outlier).
- Verifikasi konektivitas end-to-end UE→internet (ping) belum diuji ulang di environment baru; tidak memengaruhi validitas metrik Registration/PDU Session Establishment yang menjadi fokus pengukuran Tahap 1.
- Konfigurasi Helm values live-export tersimpan di [`configs/open5gs-values.yaml`](../configs/open5gs-values.yaml) dan [`configs/ueransim-gnb-values.yaml`](../configs/ueransim-gnb-values.yaml). **Perhatian**: file `open5gs-values.yaml` versi lama memiliki bug data (OP key ke-2 corrupt, lihat Bagian 3) — sudah diperbaiki di working copy sebelum deploy, tapi file di repo saat ini belum diupdate perbaikannya secara eksplisit (lihat commit terpisah).

## 7. Selanjutnya

Tahap 2: instalasi Istio strict mTLS pada cluster bare-metal yang sama, ulangi pipeline pengukuran yang identik untuk komparasi apple-to-apple dengan baseline ini.
