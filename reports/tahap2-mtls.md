# Laporan Tahap 2 — Istio mTLS pada Cluster Bare-Metal yang Sama

Tanggal eksperimen: 19–20 Agustus 2026

## 1. Tujuan

Mengukur overhead performa (Registration & PDU Session latency) akibat penambahan Zero Trust berbasis mTLS Istio pada SBI (Service-Based Interface) 5G Core, dibandingkan baseline Tahap 1 (tanpa Zero Trust) yang dijalankan di host bare-metal yang **sama** — memastikan perbandingan apple-to-apple.

## 2. Lingkungan

Identik dengan [`tahap1-baseline.md`](tahap1-baseline.md) (host, CPU, RAM, versi k3s/Helm/Open5GS/UERANSIM sama), ditambah:

| Komponen | Versi |
|---|---|
| Istio | 1.24.2 (profile `minimal`) |
| PeerAuthentication mode | **PERMISSIVE** (semula direncanakan STRICT — lihat Bagian 3 & 6 untuk alasan) |

## 3. Desain Mesh & Kendala Teknis

### 3.1 Cakupan mesh (sesuai rencana awal)

Hanya NF SBI (AMF, AUSF, BSF, NRF, NSSF, PCF, SCP, SMF, UDM, UDR) yang di-inject sidecar Istio. UPF, MongoDB, WebUI, dan UERANSIM (gNB+UE) dikecualikan (`sidecar.istio.io/inject: false`) karena memakai protokol non-HTTP (GTP-U, PFCP, RF-sim). AMF secara khusus di-exclude port N2/NGAP-nya (SCTP 38412) dari intersepsi Envoy.

### 3.2 Kendala yang ditemukan & resolusi

| # | Kendala | Root cause | Resolusi |
|---|---|---|---|
| 1 | Setiap restart AMF (untuk apply sidecar), gNB kehilangan asosiasi NGAP (`Association terminated for AMF`) dan **tidak auto-reconnect** — UE gagal attach dengan `AMF context not found` | UERANSIM tidak mengimplementasikan retry NG Setup otomatis setelah asosiasi SCTP terputus | Restart pod gNB secara manual setiap kali AMF (atau NF manapun yang memicu perubahan topologi) restart |
| 2 | Semua panggilan SBI antar-NF (mis. SCP→AUSF) gagal dengan `upstream connect error / connection termination` meski Envoy sudah ter-inject dengan benar | Service K8s untuk SBI (`open5gs-*-sbi`) memakai nama port generik `sbi`, bukan `http2-sbi` — Istio gagal mendeteksi protokol HTTP/2 cleartext (prior-knowledge) tanpa nama port eksplisit | Rename semua port Service SBI NF yang di-mesh dari `sbi` → `http2-sbi` |
| 3 | **[Kendala utama]** Setelah fix #2, panggilan `POST /nausf-auth/v1/ue-authentications` (AMF→SCP→AUSF) tetap gagal dengan `filter_chain_not_found` di sisi AUSF, walau `istioctl proxy-status` semua SYNCED dan `PeerAuthentication` STRICT ter-apply dengan benar | Open5GS mendaftarkan NF ke NRF menggunakan **pod IP langsung**, bukan nama Service Kubernetes. Saat SCP meneruskan request ke AUSF via pod IP (bukan ClusterIP), Envoy tidak mengenalinya sebagai cluster mesh yang dikenal → traffic jatuh ke `PassthroughCluster` yang **tidak** meng-origin-kan mTLS. Sisi AUSF (STRICT, hanya menerima mTLS) menolak koneksi plaintext ini → connection reset | Turunkan `PeerAuthentication` dari STRICT ke **PERMISSIVE** (lihat Bagian 6 untuk implikasi) |
| 4 | Setelah fix #3, Registration berhasil tapi **PDU Session Establishment** gagal terus (`HTTP response error [403]` dari NSSF, `Cannot find NSI by S-NSSAI[SST:1 SD:0x111111]`) | Config `nssf.config.nsiList` di chart Helm hanya mendefinisikan `sst: 1` tanpa `sd` — pola bug yang sama seperti kesalahan konfigurasi S-NSSAI pada umumnya di chart Open5GS (lihat juga bug OP key di [`tahap1-baseline.md`](tahap1-baseline.md#3-kendala-teknis--resolusi)), kali ini pada sisi NSSF (bukan AMF) | Patch ConfigMap `open5gs-nssf` menambahkan `sd: "0x111111"` pada entri `nsi`, restart NSSF |
| 5 | Setelah fix #4, error berubah jadi `HTTP response error [400]`, SCP log: `(NF discover) No NF-Instance [nnssf-nsselection:AMF]` | AMF/SCP masih menyimpan cache **NF instance ID lama** milik NSSF (dari sebelum NSSF di-restart untuk fix #4) — NRF sudah tidak mengenali ID lama tsb, tapi AMF terus query dengan ID stale itu | Restart AMF untuk memaksa re-discovery NSSF yang fresh (diikuti restart gNB lagi, lihat kendala #1) |
| 6 | Saat toggle mesh on/off berulang (untuk pengukuran baseline vs mTLS di sesi yang sama), UDR dan PCF sesekali gagal connect ke MongoDB tepat saat startup (`Failed to connect to server [mongodb://open5gs-mongodb/open5gs]`) — Kubernetes otomatis me-restart pod tsb dan berhasil pada percobaan kedua, tapi pod mendapat **IP baru**. NF lain yang sudah lebih dulu selesai restart (AMF/AUSF/SCP/UDM) masih menyimpan cache IP UDR/PCF yang **lama** dari NRF-discovery sebelumnya → semua request yang butuh UDR/PCF (termasuk `Nudm_UEAuthentication` via rantai AUSF→UDM→UDR) hang 10 detik (timeout Envoy) lalu gagal, `Registration failed [PAYLOAD_NOT_FORWARDED]` | Race timing MongoDB readiness saat banyak pod restart bersamaan — UDR/PCF start lebih cepat dari yang lain secara kebetulan, gagal connect DB, restart, dan telat "kembali" ke kondisi siap dibanding NF lain yang sudah mulai discovery lebih dulu | Setelah rollout restart massal, **cek `restartCount` semua pod** sebelum lanjut — kalau ada yang > 0, restart proaktif NF-NF yang bergantung padanya (mis. AMF, AUSF, SCP, UDM kalau UDR/PCF yang crash) untuk memaksa re-discovery IP baru. Tunggu minimal 60-120 detik pasca-restart massal sebelum uji attach |

Setelah kelima fix di atas, attach cycle (Registration + PDU Session Establishment) berjalan stabil dan konsisten pada pengujian berulang.

## 4. Pipeline Pengukuran

Identik dengan Tahap 1 — [`scripts/measure_attach_latency.py`](../scripts/measure_attach_latency.py), 30 iterasi restart, 2 IMSI/iterasi. **60/60 sampel valid** (tidak ada kegagalan/incomplete).

## 5. Hasil

Data mentah: [`results/attach_latency.csv`](../results/attach_latency.csv) (Tahap 2), [`results/attach_latency-tahap1.csv`](../results/attach_latency-tahap1.csv) (Tahap 1, disalin untuk pembanding), log: [`results/run_log.txt`](../results/run_log.txt)

| Metrik | Tahap 1 (no ZT) mean | Tahap 2 (mTLS) mean | Overhead mean | Tahap 1 p50 | Tahap 2 p50 | Overhead p50 |
|---|---|---|---|---|---|---|
| Registration (ms) | 23.60 | 72.02 | +48.42 ms (**+205.2%**) | 25.00 | 75.00 | +50.00 ms (+200.0%) |
| PDU Session Establishment (ms) | 15.57 | 43.07 | +27.50 ms (**+176.7%**) | 15.00 | 41.00 | +26.00 ms (+173.3%) |
| Total attach (ms) | 39.17 | 115.08 | +75.92 ms (**+193.8%**) | 40.00 | 117.00 | +77.00 ms (+192.5%) |

Detail penuh (p95/p99/min/max):

| Metrik | n | mean | p50 | p95 | p99 | min | max |
|---|---|---|---|---|---|---|---|
| Registration T1 | 60 | 23.60 | 25.00 | 29.00 | 43.00 | 18.00 | 51.00 |
| Registration T2 | 60 | 72.02 | 75.00 | 106.00 | 109.00 | 52.00 | 128.00 |
| PDU T1 | 60 | 15.57 | 15.00 | 17.00 | 18.00 | 14.00 | 18.00 |
| PDU T2 | 60 | 43.07 | 41.00 | 53.00 | 59.00 | 38.00 | 63.00 |
| Total T1 | 60 | 39.17 | 40.00 | 47.00 | 59.00 | 32.00 | 66.00 |
| Total T2 | 60 | 115.08 | 117.00 | 156.00 | 163.00 | 92.00 | 167.00 |

### Uji statistik (Mann-Whitney U, sesuai rencana metodologi)

| Metrik | U | z | p-value | Rank-biserial r (effect size) |
|---|---|---|---|---|
| Registration | 0.0 | -9.47 | 2.9×10⁻²¹ | 1.000 |
| PDU Session | 0.0 | -9.56 | 1.2×10⁻²¹ | 1.000 |
| Total attach | 0.0 | -9.46 | 3.2×10⁻²¹ | 1.000 |

U=0 menunjukkan **separasi sempurna** — setiap sampel Tahap 2 lebih besar dari setiap sampel Tahap 1 untuk ketiga metrik. Perbedaan sangat signifikan secara statistik (p≈0) dengan effect size maksimum (r=1.0), bukan kebetulan/noise pengukuran.

## 5.1 Resource Usage (CPU/RAM) — Baseline vs mTLS

Diukur via query langsung ke Prometheus HTTP API (`container_cpu_usage_seconds_total`, `container_memory_working_set_bytes`), rata-rata selama window ±41-50 detik yang tumpang tindih dengan 10 iterasi siklus attach (representatif dari beban kerja normal). PVC 10Gi + retensi 15 hari sudah ditambahkan ke Prometheus (lihat catatan infrastruktur di bawah) sebelum pengukuran ini diambil, sehingga data persisten.

| Kondisi | CPU total 10 NF SBI (millicore) | RAM total 10 NF SBI (MiB) |
|---|---|---|
| Tanpa Zero Trust (baseline) | 12.54 | 96.83 |
| Dengan mTLS (app + sidecar) | 48.08 (app: 9.83, sidecar: 38.25) | 495.62 (app: 142.03, sidecar: 353.59) |
| **Overhead** | **+283.6%** | **+411.8%** |

Rincian per-NF/per-container tersimpan di [`results/resource_usage_no-zt.json`](../results/resource_usage_no-zt.json) dan [`results/resource_usage_mtls.json`](../results/resource_usage_mtls.json) (raw Prometheus API response, termasuk breakdown app-only vs `istio-proxy`).

**Temuan kunci**: sidecar Envoy (`istio-proxy`) secara individual mengonsumsi resource **lebih besar** daripada proses NF Open5GS yang diamankannya (sidecar/app CPU 3.67×, RAM 3.32× — dihitung dari kondisi mTLS saja), dan dibandingkan terhadap kondisi tanpa Zero Trust sama sekali, total resource footprint 10 NF SBI naik **+283.6% CPU** dan **+411.8% RAM**. NF Open5GS memang ringan (C-based, single-purpose), sementara Envoy adalah proxy serba-guna dengan baseline memory footprint tetap terlepas dari besar-kecilnya beban NF yang diproksikannya. Temuan ini konsisten arah dengan Bremler-Barr et al. (2024) yang mendapati Istio memakai CPU 2–3× lebih besar dibanding service mesh lain (lihat [`literature/slr-kajian-literatur.md`](../literature/slr-kajian-literatur.md), entri No. 4).

**Catatan infrastruktur**: Prometheus awalnya berjalan tanpa PersistentVolumeClaim (ephemeral/emptyDir), sehingga data historis dari sesi pengukuran pertama (kondisi mTLS) sempat hilang saat pod Prometheus restart akibat insiden sertifikat k3s kedaluwarsa (host idle beberapa hari). Sudah diperbaiki via `helm upgrade` menambahkan `storageSpec` dengan PVC 10Gi (`local-path` storage class) dan retensi 15 hari.

**Catatan validitas pengukuran baseline**: percobaan pengukuran baseline pertama menghasilkan angka CPU SCP anomali (251.70 millicore, ~25× lipat dari kondisi normal) karena diambil saat sistem masih dalam kondisi gagal registrasi (`PAYLOAD_NOT_FORWARDED`) akibat cache NF endpoint basi pasca-restart massal (lihat root cause di bawah). Data tersebut dibuang dan pengukuran diulang setelah sistem dikonfirmasi stabil (2× siklus attach berhasil berturut-turut) — angka pada tabel di atas adalah hasil pengukuran ulang yang valid.

## 5.2 Throughput Data-Plane

Diukur via `iperf3` dari UE (bound ke interface `uesimtun0`) ke server iperf3 di namespace `open5gs`, 10 iterasi × 10 detik per kondisi.

| Kondisi | n | mean received (Mbps) | min | max |
|---|---|---|---|---|
| Tanpa Zero Trust | 9 | 307.04 | 302.95 | 315.75 |
| Dengan mTLS | 10 | 306.80 | 302.45 | 313.34 |
| **Selisih** | | **-0.24 Mbps (-0.08%)** | | |

Data mentah: [`results/throughput_no-zt.csv`](../results/throughput_no-zt.csv), [`results/throughput_mtls.csv`](../results/throughput_mtls.csv).

**Temuan kunci — mengonfirmasi hipotesis desain mesh**: throughput data-plane **praktis tidak terpengaruh** oleh penerapan mTLS (selisih -0.08%, dalam rentang noise pengukuran). Ini sesuai ekspektasi arsitektural: UPF (yang menangani trafik data-plane N3/N6, termasuk jalur yang dilewati iperf3 di eksperimen ini) sengaja **tidak** dimasukkan ke dalam cakupan *mesh* Istio (lihat Bagian 3.1) karena menggunakan protokol non-HTTP (GTP-U). Overhead Zero Trust/mTLS yang signifikan (Bagian 5.1) murni terjadi pada *control plane* (SBI), tidak merembet ke *user plane*. Temuan ini penting untuk pembahasan skripsi: klaim "overhead Zero Trust" harus dibatasi eksplisit pada control-plane signaling, bukan pada kualitas layanan data pengguna.

## 6. Catatan & Limitasi Penting

- **mTLS coverage tidak 100% — ini temuan substantif, bukan sekadar keterbatasan teknis.** Karena PeerAuthentication diturunkan ke PERMISSIVE (kendala #3), dan karena Open5GS melakukan SBI discovery berbasis **pod IP langsung** (bukan nama Service K8s), sebagian jalur komunikasi NF-ke-NF — termasuk jalur kritis **AMF→SCP→AUSF untuk autentikasi UE** (`POST /nausf-auth/v1/ue-authentications`) — terverifikasi tetap berjalan sebagai **plaintext melalui `PassthroughCluster`**, bukan benar-benar terenkripsi mTLS, walau tetap melewati sidecar Envoy. Ini diverifikasi langsung dari access log Envoy (`istio-proxy`) pada saat pengujian: koneksi SCP→AUSF konsisten muncul dengan tag `PassthroughCluster ... allow_any`, bukan `outbound|7777||open5gs-ausf-sbi...` (cluster bernama yang berarti mTLS-terkelola). Sebaliknya, traffic yang dialamatkan lewat nama Service K8s (mis. NF→NRF) berhasil ter-mTLS dengan benar (cluster bernama, "default" TLS transport socket).
- **Implikasi untuk interpretasi angka overhead**: overhead ~194% yang terukur adalah kombinasi dari (a) overhead proxying Envoy (ekstra hop untuk SEMUA traffic SBI yang di-mesh, termasuk yang akhirnya tetap plaintext) dan (b) overhead kriptografi mTLS murni (hanya untuk traffic yang benar-benar ter-enkripsi, mis. panggilan ke NRF). Angka ini **bukan** overhead "mTLS murni" dalam arti sempit — melainkan overhead sistem service-mesh secara keseluruhan pada arsitektur SBA yang belum sepenuhnya Service-name-based. Ini penting ditulis eksplisit di bab pembahasan skripsi supaya klaim "overhead Zero Trust" tidak overstate cakupan proteksi yang sebenarnya tercapai.
- **Kenapa tidak dipaksa STRICT penuh**: opsi yang tersedia adalah (a) PERMISSIVE seperti sekarang, atau (b) memodifikasi Open5GS agar NF saling advertise via nama Service K8s alih-alih pod IP (chart Helm yang dipakai tidak mengekspos opsi ini secara langsung, perlu override config native Open5GS per-NF) — dinilai di luar cakupan waktu eksperimen ini, dicatat sebagai potensi kerja lanjutan / limitasi.
- **Independensi sampel**: sama seperti Tahap 1, 60 baris adalah 30 cluster berpasangan (2 IMSI per restart event), bukan 60 sampel i.i.d. — sudah diakomodasi dengan memakai Mann-Whitney U (nonparametrik) alih-alih t-test, sesuai rencana di Bagian 4 [`tahap2-istio-mtls.md`](tahap2-istio-mtls.md).
- Kendala #1 (gNB tidak auto-reconnect NGAP) relevan untuk Tahap 3 (replikasi ke AKS) — pastikan urutan restart AMF→gNB diikuti kalau ada perubahan konfigurasi cluster.

## 7. Selanjutnya

Tahap 3: replikasi stack identik (termasuk seluruh fix di Bagian 3) ke Azure Kubernetes Service (AKS).
