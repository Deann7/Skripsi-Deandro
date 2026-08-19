# Laporan Tahap 1 — Baseline On-Premises Kubernetes (Tanpa Zero Trust)

Tanggal eksperimen: 4–6 Agustus 2026

## 1. Tujuan

Membangun baseline kinerja 5G Core Service-Based Architecture (SBA) di atas Kubernetes on-premises **tanpa** Zero Trust/mutual TLS, sebagai pembanding untuk Tahap 2 (dengan Istio strict mTLS). Baseline ini mengukur:

- Waktu UE Registration
- Waktu PDU Session Establishment
- Resource usage (CPU/RAM) per pod Network Function

## 2. Lingkungan

| Komponen | Versi/Spesifikasi |
|---|---|
| VM host | Ubuntu, 6 vCPU, 9.5 GB RAM |
| Orkestrasi | k3s v1.36.2+k3s1 (single-node) |
| Helm | 3.21.3 |
| 5G Core | Open5GS (chart `gradiant/open5gs` v2.2.0, app v2.7.0), mode 5G SA |
| gNB + UE simulator | UERANSIM v3.2.6 (chart `gradiant/ueransim-gnb` v0.2.6), RF-simulation |
| Monitoring | kube-prometheus-stack v88.1.3 (Prometheus + Grafana + kube-state-metrics + node-exporter) |

Network Functions yang di-deploy: AMF, AUSF, BSF, NRF, NSSF, PCF, SCP, SMF, UDM, UDR, UPF, MongoDB (subscriber DB), WebUI. Komponen 4G EPC (HSS, MME, PCRF, SGWC, SGWU) dinonaktifkan karena di luar cakupan (5G SA only).

Subscriber uji: 2 IMSI (999700000000001, 999700000000002), slice S-NSSAI SST=1 SD=0x111111, DNN `internet`.

## 3. Kendala Teknis & Resolusi

| # | Kendala | Resolusi |
|---|---|---|
| 1 | Chart repo Helm 404 | Pindah ke instalasi via OCI registry (`oci://registry-1.docker.io/gradiant/...`) |
| 2 | Chart version 2.8.0 invalid mediatype | Turun ke versi 2.2.0 |
| 3 | Image `bitnami/mongodb:5.0.10-*` hilang dari Docker Hub (kebijakan Bitnami 2025 memindahkan tag lama ke org `bitnamilegacy`) | Ganti ke `bitnamilegacy/mongodb:4.4.15` |
| 4 | MongoDB `:latest` crash (Illegal instruction) — vCPU virtual VM tidak mendukung instruksi AVX yang dibutuhkan MongoDB 5.0+ | Turun ke MongoDB 4.4.15 (tidak butuh AVX) |
| 5 | Image MongoDB hardcoded kedua kalinya di init-container chart `open5gs-webui` (tidak ada override di `values.yaml`) | Patch langsung file chart lokal (`deployment.yaml`) |
| 6 | SMF crash karena konfigurasi freeDiameter/Gx (PCRF, interface 4G legacy) tertinggal aktif | `smf.config.pcrf.enabled=false` |
| 7 | NG Setup gagal, `slice-not-supported` | AMF default `plmn_support` tidak punya `sd`, sedangkan UERANSIM default `sd=0x111111`. Fix: samakan `sd=0x111111` di AMF **dan** subscriber DB (bukan menghapus `sd` di sisi UERANSIM — sempat dicoba, malah merusak PDU Session karena S-NSSAI harus match persis) |
| 8 | `--set` Helm pada elemen list (`plmnList[0].s_nssai[0].sd`) mereset seluruh elemen list (menghapus `sst`, `plmn_id` yang tidak disebut ulang) | Set seluruh field elemen list sekaligus dalam satu `--set` |
| 9 | AMF pod tidak auto-restart saat ConfigMap berubah (chart tidak punya config-checksum annotation) | Manual `kubectl rollout restart deployment/open5gs-amf` tiap perubahan config |
| 10 | MongoDB readiness probe terlalu ketat (timeout 5s) di bawah tekanan CPU → pod ter-exclude dari Service Endpoints walau proses sehat | Perlonggar `readinessProbe`/`livenessProbe` timeout & threshold |
| 11 | Dua pod MongoDB rebutan RWO volume (deadlock saat rolling update) | Force-delete pod macet, `mongodb.updateStrategy.type=Recreate` |
| 12 | Deployment `open5gs-populate` bawaan chart menghasilkan dokumen subscriber cacat/stale lintas revisi | Dihapus, subscriber diprovisioning manual via one-off pod `open5gs-dbctl` |
| 13 | 2x resize VM (RAM 3.8→9.5 GB, vCPU 3→6) menyebabkan pod stuck `Unknown` & load average sempat 27.42 pasca-boot | Force-delete pod macet, tunggu stabil |
| 14 | UE stuck di timer T3346 (back-off) pasca-reboot | Restart pod UERANSIM |
| 15 | Ping UE→internet 100% loss meski PFCP/GTP-U session established di UPF | Root cause: instabilitas radio-link pasca-reboot (`Signal lost for cell`, bukan bug config NAT/MASQUERADE — sudah diverifikasi benar). **Diskip** per keputusan pembimbing eksperimen; tidak menghalangi metrik inti (Registration & PDU Session Establishment) |
| 16 | UDR sempat `0/1 Not Ready` (`FailedMount: object open5gs/open5gs-udr not registered`) pasca-restart | Self-healed setelah pod restart berikutnya |

## 4. Pipeline Pengukuran

### 4.1 Resource usage (CPU/RAM per pod)

kube-prometheus-stack terpasang di namespace `monitoring`, scraping `container_cpu_usage_seconds_total` dan `container_memory_working_set_bytes` per pod di namespace `open5gs` (cAdvisor via kubelet + kube-state-metrics). Diverifikasi via query langsung ke Prometheus HTTP API. Contoh RAM per pod:

```
open5gs-mongodb   274.8 MiB
open5gs-amf        44.5 MiB
open5gs-webui       59.2 MiB
open5gs-smf         27.1 MiB
open5gs-upf         18.2 MiB
```

### 4.2 Latency Registration & PDU Session Establishment

Script: [`scripts/measure_attach_latency.py`](../scripts/measure_attach_latency.py)

Metodologi: pod UE (UERANSIM, 2 IMSI) di-restart tiap iterasi untuk memicu siklus *cold attach* penuh (RRC Setup → NAS Registration → PDU Session Establishment). Timestamp diambil langsung dari log NAS UERANSIM (presisi milidetik):

- `reg_latency_ms` = waktu antara `Sending RRC Setup Request` → `Initial Registration is successful`
- `pdu_latency_ms` = waktu antara `Sending PDU Session Establishment Request` → `PDU Session establishment is successful`
- `total_latency_ms` = `Sending RRC Setup Request` → `PDU Session establishment is successful`

Dijalankan 30 iterasi restart (2 IMSI/iterasi = 60 sampel, 59 valid — 1 sampel gagal lengkap karena timing log-follow terlewat).

## 5. Hasil

Data mentah: [`results/attach_latency.csv`](../results/attach_latency.csv), log lengkap: [`results/run_log.txt`](../results/run_log.txt)

| Metrik | n | mean | p50 | p95 | p99 | min | max |
|---|---|---|---|---|---|---|---|
| Registration (ms) | 59 | 408.10 | 321.00 | 705.00 | 1736.00 | 59.00 | 2971.00 |
| PDU Session Establishment (ms) | 59 | 320.27 | 292.00 | 549.00 | 700.00 | 110.00 | 1322.00 |
| Total attach (ms) | 59 | 728.44 | 631.00 | 1040.00 | 3058.00 | 308.00 | 3401.00 |

## 6. Catatan & Limitasi

- Terdapat outlier signifikan (iterasi ke-23: Registration 2971 ms) yang diduga akibat CPU jitter pada VM dengan resource terbatas (single-node k3s berbagi CPU dengan seluruh core network + monitoring stack). Ini relevan untuk pembahasan limitasi eksperimen dan konteks p99 yang lebar.
- Verifikasi konektivitas end-to-end UE→internet (ping) tidak diselesaikan (instabilitas radio-link simulasi pasca-reboot VM), tidak memengaruhi validitas metrik Registration/PDU Session Establishment yang menjadi fokus pengukuran Tahap 1.
- Konfigurasi Helm values live-export tersimpan di [`configs/open5gs-values.yaml`](../configs/open5gs-values.yaml) dan [`configs/ueransim-gnb-values.yaml`](../configs/ueransim-gnb-values.yaml) untuk reproducibility, ditambah catatan image patch manual (`bitnamilegacy/mongodb:4.4.15` pada MongoDB dan init-container WebUI).
- **Independensi sampel**: kedua IMSI diukur dari satu pod UERANSIM yang sama per iterasi restart (lihat `scripts/measure_attach_latency.py`), sehingga keduanya berbagi kondisi sistem (beban CPU host, timing restart) yang identik dalam satu iterasi. Ini terlihat jelas pada iterasi ke-23, di mana kedua IMSI melonjak bersamaan (2971 ms dan 1736 ms) — indikasi shared-cause (CPU jitter), bukan dua kejadian lambat yang independen. Implikasinya, 59 baris data lebih tepat diperlakukan sebagai **30 cluster berpasangan**, bukan 59 sampel i.i.d. Untuk uji statistik pembanding Tahap 1 vs Tahap 2 (mTLS), akan digunakan metode nonparametrik (mis. Mann-Whitney U atau bootstrap CI pada median) yang lebih toleran terhadap skew dan tidak mengasumsikan independensi penuh antar 59 titik.
- **Cakupan pengukuran**: seluruh 30 iterasi dijalankan dalam satu sesi kontinu pada satu kali boot VM. Belum ada pengulangan pada sesi/waktu berbeda untuk mengecek variasi run-to-run akibat kondisi host (mis. thermal, background process). Estimasi p99 khususnya perlu dibaca dengan hati-hati karena n=59 memberi confidence interval yang lebar untuk persentil ekstrem ini.

## 7. Selanjutnya

Tahap 2: instalasi Istio strict mTLS pada cluster on-prem yang sama, ulangi pipeline pengukuran yang identik untuk komparasi.
