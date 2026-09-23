# BAB 3 METODOLOGI PENELITIAN

*Draft — mengikuti sistematika UI. Menjelaskan desain eksperimen, arsitektur sistem yang diuji, dan prosedur pengukuran sesuai cakupan yang dijanjikan pada Bab 1.6–1.7. Status: draft awal, perlu direview pembimbing. Sumber utama: `reports/tahap1-baseline.md`, `reports/tahap2-istio-mtls.md`, `reports/tahap2-mtls.md`, `reports/tahap3-aks-plan.md`, dan `configs/*.yaml` (live-export konfigurasi aktual).*

Bab ini menjelaskan bagaimana penelitian dirancang dan dijalankan untuk menjawab rumusan masalah pada Bab 1. Pembahasan diorganisasikan ke dalam tujuh sub-bab: desain penelitian (3.1), arsitektur sistem yang diuji (3.2), lingkungan eksperimen kedua platform (3.3), prosedur eksperimen tiga tahap (3.4), metode pengumpulan data (3.5), teknik analisis data (3.6), dan keterbatasan metodologis (3.7).

---

## 3.1 Desain Penelitian

Penelitian ini menggunakan desain **eksperimental kuantitatif komparatif**, dengan dua variabel independen yang dimanipulasi secara faktorial:

1. **Platform deployment**: Kubernetes *on-premises* (bare-metal) vs Azure Kubernetes Service (AKS).
2. **Kondisi Zero Trust**: tanpa Zero Trust (baseline) vs dengan Zero Trust berbasis Istio mTLS.

Kombinasi kedua variabel ini menghasilkan matriks eksperimen 2×2 (Tabel 3.1), mengikuti rencana analisis yang telah ditetapkan sejak tahap perencanaan (lihat `reports/tahap3-aks-plan.md` Bagian 6).

**Tabel 3.1 — Matriks Desain Eksperimen 2×2**

| | Tanpa Zero Trust | Dengan Istio mTLS |
|---|---|---|
| **On-premises (k3s, bare-metal)** | Tahap 1 | Tahap 2 |
| **Azure Kubernetes Service (AKS)** | Tahap 3 (baseline) | Tahap 3 (mTLS) |

Variabel dependen (metrik yang diukur) pada setiap sel matriks adalah: (a) waktu *UE Registration*, (b) waktu *PDU Session Establishment*, (c) throughput *data-plane*, dan (d) utilisasi CPU/RAM per Network Function. Definisi operasional dan metode pengukuran setiap metrik dijelaskan pada Sub-bab 3.5.

Unit analisis utama untuk menjawab pertanyaan penelitian bukan nilai absolut tiap sel, melainkan **overhead relatif** (persentase perubahan) yang ditimbulkan Zero Trust *dalam* tiap platform (baris Tabel 3.1), yang kemudian dibandingkan **lintas platform** (kolom Tabel 3.1) untuk menjawab sub-pertanyaan penelitian ke-2 (Bab 1.2) — apakah besar overhead tersebut konsisten atau berbeda antara AKS dan on-premises.

---

## 3.2 Arsitektur Sistem yang Diuji

### 3.2.1 Implementasi 5G Core SBA

5G Core diimplementasikan menggunakan **Open5GS** (mode 5G *Standalone*, app versi 2.7.0), sebuah implementasi *open-source* SBA yang mencakup seluruh Network Function relevan yang telah dijabarkan pada Tabel 2.1 (Bab 2): AMF, AUSF, BSF, NRF, NSSF, PCF, SCP, SMF, UDM, UDR, dan UPF, ditambah MongoDB (basis data pelanggan) dan WebUI (antarmuka administrasi). Seluruh NF di-deploy sebagai Deployment Kubernetes terpisah menggunakan Helm chart `gradiant/open5gs` (bare-metal: v2.2.0; AKS: v2.3.4 — perbedaan versi chart pada AKS dijelaskan pada Sub-bab 3.4.3 dan dicatat sebagai keterbatasan pada Sub-bab 3.7, disebabkan chart repository klasik yang dipakai pada Tahap 1/2 sudah dipensiunkan pihak pengembang menjelang eksekusi Tahap 3).

RAN (*Radio Access Network*) disimulasikan menggunakan **UERANSIM** (v3.2.6, mode RF-*simulation*, chart `gradiant/ueransim-gnb` v0.2.6), yang mensimulasikan satu gNB dan dua UE (subscriber) dalam satu Deployment. Konfigurasi subscriber uji identik pada seluruh tahap eksperimen: dua IMSI (`999700000000001`, `999700000000002`), *network slice* tunggal S-NSSAI (SST=1, SD=`0x111111`), DNN `internet`.

### 3.2.2 Prosedur yang Diukur: Registration dan PDU Session Establishment

Dua prosedur signaling 5G yang menjadi fokus pengukuran latensi mengikuti definisi 3GPP TS 23.502 [14]: **Registration procedure** (UE mengautentikasi diri ke jaringan melalui AMF↔AUSF↔UDM, sesuai prosedur 5G-AKA pada 3GPP TS 33.501 [5]) dan **PDU Session Establishment procedure** (UE meminta AMF↔SMF↔UPF membangun jalur data-plane, mencakup alokasi alamat IP dan pembentukan tunnel GTP-U N3). Kedua prosedur ini dipilih karena representatif terhadap *user-perceived latency* saat perangkat pertama kali terhubung ke jaringan (*cold attach*), dan merupakan metrik yang sama yang digunakan Kulkarni dan Fahmy [7][8] — metodologi yang diperluas penelitian ini (lihat Bab 2.3).

### 3.2.3 Cakupan Zero Trust: Desain Service Mesh Istio

Zero Trust diimplementasikan menggunakan **Istio** *service mesh* (v1.24.2 di kedua platform) dengan pola *sidecar proxy* (Envoy). Sesuai ruang lingkup yang ditetapkan pada Bab 1.6, cakupan *mesh* dibatasi secara sengaja berdasarkan jenis protokol tiap antarmuka 5G Core, karena Envoy hanya dapat memproksikan trafik HTTP/HTTP2/TCP secara transparan dan efektif, bukan protokol khusus telekomunikasi seperti SCTP atau GTP-U (Tabel 3.2).

**Tabel 3.2 — Cakupan Service Mesh Istio Berdasarkan Jenis Antarmuka**

| Antarmuka | Protokol | Contoh Trafik | Masuk *Mesh* Istio? |
|---|---|---|:---:|
| SBI (Namf, Nsmf, Npcf, Nnrf, Nudm, Nudr, Nausf, Nnssf, Nbsf) | HTTP/2 | AMF↔AUSF, SMF↔PCF, dst. | **Ya** |
| N2 (AMF↔gNB, NGAP) | SCTP | Signaling RAN↔Core | Tidak |
| N3 (UPF↔gNB), N4 (UPF↔SMF) | GTP-U / PFCP (UDP) | Data-plane pengguna | Tidak |
| RF-simulation (gNB↔UE) | UDP proprieter | Simulasi radio | Tidak |
| Wire protocol MongoDB | TCP kustom | NF↔basis data pelanggan | Tidak |

Dengan demikian, pod yang di-*inject* sidecar Istio adalah sepuluh NF SBI: AMF, AUSF, BSF, NRF, NSSF, PCF, SCP, SMF, UDM, UDR. Pod yang dikecualikan dari *mesh* (anotasi `sidecar.istio.io/inject: "false"`) adalah UPF, MongoDB, WebUI, serta seluruh pod UERANSIM (gNB dan UE) — kecualian bagi UPF ditemukan bersifat wajib, bukan opsional (lihat Sub-bab 3.4.3, Kendala #2). AMF memerlukan perlakuan khusus karena pod yang sama menghadap dua antarmuka berbeda protokol (SBI/HTTP2 ke NF lain, N2/SCTP ke gNB): AMF tetap di-*inject* sidecar (mesh diperlukan untuk sisi SBI-nya), namun port N2 (38412) dikecualikan dari intersepsi Envoy melalui anotasi `traffic.sidecar.istio.io/excludeInboundPorts`.

**Mode PeerAuthentication yang digunakan adalah PERMISSIVE, bukan STRICT.** Keputusan ini bukan pilihan desain awal, melainkan **keterbatasan struktural yang ditemukan secara empiris** pada Tahap 2 dan dikonfirmasi identik pada Tahap 3 (AKS): Open5GS mendaftarkan setiap NF ke NRF menggunakan **alamat pod IP langsung**, bukan nama Service Kubernetes. Ketika satu NF meneruskan permintaan ke NF lain melalui pod IP (bukan ClusterIP/nama Service), Envoy tidak mengenali tujuan tersebut sebagai *cluster* mesh yang terdaftar, sehingga trafik jatuh ke jalur `PassthroughCluster` yang tidak meng-*origin*-kan mTLS secara otomatis. Pada mode STRICT, sisi penerima menolak koneksi *plaintext* semacam ini secara total (`connection_termination`), menyebabkan seluruh prosedur autentikasi UE gagal. Detail investigasi teknis, bukti log Envoy, dan implikasinya terhadap interpretasi hasil didokumentasikan pada `reports/tahap2-mtls.md` Bagian 3 dan 6, serta dibahas kembali sebagai temuan penelitian pada Bab 4.

---

## 3.3 Lingkungan Eksperimen

### 3.3.1 Platform On-Premises (Tahap 1 & 2)

**Tabel 3.3 — Spesifikasi Lingkungan On-Premises**

| Komponen | Versi/Spesifikasi |
|---|---|
| Host | Laptop dual-boot Ubuntu 22.04.5 LTS, bare-metal |
| CPU | AMD Ryzen 5 5625U, 6 core / 12 thread |
| RAM | 15 GB |
| Orkestrasi | k3s v1.36.3+k3s1, *single-node* |
| Helm | 3.21.4 |
| Monitoring | kube-prometheus-stack v88.1.3 |

### 3.3.2 Platform Azure Kubernetes Service (AKS) (Tahap 3)

**Tabel 3.4 — Spesifikasi Lingkungan AKS**

| Komponen | Versi/Spesifikasi |
|---|---|
| Region | Indonesia Central (`indonesiacentral`) |
| Node pool | 1 node, `Standard_D4s_v5` (4 vCPU / 16 GB RAM), tier Free |
| CNI | Azure CNI Overlay |
| Orkestrasi | AKS terkelola, Kubernetes v1.35.7 |
| Helm | 3.21.4 (identik) |
| Monitoring | kube-prometheus-stack (versi terbaru saat instalasi, tidak dikunci ke v88.1.3) |

**Deviasi dari rencana awal**: `reports/tahap3-aks-plan.md` Bagian 0 merekomendasikan menyamakan spesifikasi *node* AKS dengan host on-premises (6 vCPU/15 GB, mis. `Standard_D6s_v5`) demi perbandingan platform yang lebih murni (mengisolasi efek jaringan/virtualisasi cloud dari efek ukuran mesin). Karena keterbatasan kuota *subscription* trial yang tersedia, node yang benar-benar terprovisi adalah `Standard_D4s_v5` (4 vCPU/16 GB) — lebih kecil dari host on-premises pada dimensi vCPU. Implikasi keterbatasan ini terhadap interpretasi hasil dibahas pada Sub-bab 3.7 dan Bab 4: meski demikian, latensi baseline (tanpa Zero Trust) yang terukur pada kedua platform ternyata sangat berdekatan (selisih ±7%, lihat Bab 4), mengindikasikan bahwa perbedaan vCPU pada rentang ini tidak mendominasi hasil pengukuran latensi *cold-attach* berbasis restart yang digunakan penelitian ini.

Kedua platform menjalankan topologi *single-node* — keputusan yang disengaja agar variabel yang dibandingkan adalah karakteristik platform (jaringan CNI, virtualisasi, model *service discovery*) dan bukan efek penjadwalan *multi-node* atau replikasi.

---

## 3.4 Prosedur Eksperimen

### 3.4.1 Tahap 1 — Baseline On-Premises (Tanpa Zero Trust)

Open5GS dan UERANSIM di-*install* pada k3s menggunakan konfigurasi Helm values yang tersimpan di `configs/open5gs-values.yaml` dan `configs/ueransim-gnb-values.yaml`. Sebelum pengukuran dijalankan, seluruh subscriber diverifikasi telah tersimpan benar di MongoDB (kredensial OPc sesuai kunci UE yang dikonfigurasi UERANSIM), dan Deployment `open5gs-populate` (bertugas menyuntik data subscriber awal) dihapus setelah verifikasi untuk menghindari potensi konflik data pada revisi berikutnya. Rincian kendala teknis yang ditemukan dan cara mengatasinya (bug repositori chart, *hardcoded image* MongoDB pada *init-container* WebUI, bug data kunci OP subscriber) didokumentasikan pada `reports/tahap1-baseline.md` Bagian 3.

### 3.4.2 Tahap 2 — On-Premises dengan Istio mTLS

Istio (profil `minimal`) di-*install* pada *cluster* yang **sama** dengan Tahap 1 (bukan *cluster* baru), memastikan perbandingan Tahap 1 vs Tahap 2 murni mengisolasi efek penambahan *mesh*, tanpa perubahan variabel lain. Desain cakupan *mesh* mengikuti Sub-bab 3.2.3. Proses eksekusi Tahap 2 melalui enam iterasi debugging sebelum mencapai kondisi stabil, dengan akar masalah yang teridentifikasi berkisar dari kesalahan penamaan *port* Service (Istio gagal mendeteksi protokol HTTP/2 *cleartext* tanpa awalan nama port `http2-`), konfigurasi *slice* NSSF yang tidak lengkap (`nsiList` tanpa bidang `sd`), hingga masalah struktural *service discovery* berbasis pod IP yang mendasari keputusan PERMISSIVE (Sub-bab 3.2.3). Kronologi lengkap keenam kendala dan resolusinya didokumentasikan pada `reports/tahap2-mtls.md` Bagian 3, karena bersifat prosedural/instrumental (bukan temuan substantif penelitian), namun dua di antaranya — keterbatasan *service discovery* berbasis pod IP (mendasari keputusan PERMISSIVE) dan UERANSIM yang tidak melakukan *reconnect* NGAP otomatis setelah AMF *restart* — diangkat kembali sebagai temuan pada Bab 4 karena berimplikasi langsung terhadap interpretasi cakupan proteksi mTLS yang sesungguhnya tercapai.

### 3.4.3 Tahap 3 — Replikasi ke Azure Kubernetes Service (AKS)

Tahap 3 mereplikasi seluruh langkah Tahap 1 dan 2 secara berurutan pada satu *cluster* AKS yang sama (baseline diukur terlebih dahulu, kemudian Istio ditambahkan pada *cluster* yang sama untuk pengukuran mTLS), mengikuti prinsip isolasi variabel yang sama seperti Tahap 1→2. Seluruh perbaikan konfigurasi yang telah diketahui dari Tahap 1 dan 2 (bug kunci OP, konfigurasi *slice* NSSF, penamaan *port* SBI) diterapkan secara proaktif sejak awal instalasi AKS, sesuai rencana pada `reports/tahap3-aks-plan.md`.

Meskipun demikian, replikasi pada AKS memunculkan sejumlah kendala baru yang **tidak pernah muncul** pada Tahap 1/2 — sebagian besar bersumber dari karakteristik platform *managed cloud* yang berbeda dari *bare-metal* yang sepenuhnya dikontrol operator, dan karena itu relevan langsung dengan pertanyaan penelitian (Tabel 3.5).

**Tabel 3.5 — Kendala Baru yang Ditemukan Khusus pada AKS**

| # | Kendala | Root Cause | Resolusi |
|---|---|---|---|
| 1 | AMF gagal *start* (`socket create ... Protocol not supported`) — modul kernel SCTP tidak tersedia | AKS menerapkan *CIS Benchmark hardening* secara *default* pada *image* node, yang membajak `modprobe sctp` (mengarahkannya ke `/bin/true`) untuk memblokir protokol "tidak umum" | Muat ulang modul kernel SCTP secara manual pada *node* (`kubectl debug node` dengan profil *privileged*) — **tidak persisten**, harus diulang setiap *node* di-*recreate* (mis. setelah *cluster* di-*stop*/*start*) |
| 2 | Throughput *data-plane* melalui UPF gagal total (koneksi TCP berhasil, tetapi data tidak pernah kembali) meski UPF hanya di-*exclude* pada port *inbound*-nya (N3/N4) | Trafik **outbound** UPF (hasil NAT/MASQUERADE menuju tujuan eksternal) tetap di-intersepsi Envoy karena hanya port *inbound* yang dikecualikan; UPF juga sama sekali tidak memiliki peran SBI/HTTP sehingga secara arsitektural tidak semestinya berada dalam *mesh* sama sekali | Keluarkan UPF **sepenuhnya** dari *mesh* (`sidecar.istio.io/inject: "false"`), bukan hanya *exclude* port tertentu — koreksi metodologis yang turut direkomendasikan untuk revisi desain *mesh* Tahap 2 (lihat Bab 4) |
| 3 | *Path MTU black hole* — koneksi TCP berhasil melakukan *handshake* dan mengirim permintaan, tetapi respons tidak pernah diterima kembali oleh UE | MTU antarmuka `ogstun` UPF (default 1500) tidak disesuaikan dengan MTU tunnel UE (1400, sesuai konfigurasi SMF), dan Azure NSG memblokir ICMP secara *default* sehingga mekanisme *Path MTU Discovery* tidak dapat memberi tahu pengirim untuk mengecilkan ukuran paket | Samakan MTU `ogstun` UPF ke 1400 secara manual — sama seperti Kendala #1, tidak persisten lintas *restart* pod UPF |

Ketiga kendala di atas bersifat spesifik-platform (tidak ditemukan padanannya pada *bare-metal*) dan diangkat kembali sebagai temuan penelitian pada Bab 4, karena secara langsung menjawab sub-pertanyaan penelitian ke-2 (Bab 1.2) mengenai faktor infrastruktur yang mendorong perbedaan platform.

---

## 3.5 Metode Pengumpulan Data

### 3.5.1 Latensi Prosedural (Registration & PDU Session Establishment)

Latensi diukur menggunakan skrip otomatis (`scripts/measure_attach_latency.py` untuk on-premises; varian `scripts/measure_attach_latency_aks.py` untuk AKS, path keluaran dipisah eksplisit agar data kedua platform tidak saling tertimpa). Metodologi pengukuran:

1. Pod UE (UERANSIM, memuat 2 IMSI) dihapus (`kubectl delete pod`) untuk memicu siklus ***cold attach*** penuh — Kubernetes secara otomatis membuat ulang pod, dan UERANSIM menjalankan kembali seluruh prosedur RRC Setup → NAS Registration → PDU Session Establishment dari awal.
2. Log UERANSIM dipantau secara *real-time* (`kubectl logs -f`), dan empat *timestamp* diekstraksi langsung dari baris log dengan presisi milidetik:
   - `t_rrc` — saat `Sending RRC Setup Request` dikirim,
   - `t_reg_ok` — saat `Initial Registration is successful`,
   - `t_pdu_req` — saat `Sending PDU Session Establishment Request` dikirim,
   - `t_pdu_ok` — saat `PDU Session establishment is successful`.
3. Tiga metrik turunan dihitung: `reg_latency_ms = t_reg_ok - t_rrc`, `pdu_latency_ms = t_pdu_ok - t_pdu_req`, `total_latency_ms = t_pdu_ok - t_rrc`.
4. Siklus diulang sebanyak **30 iterasi** pada on-premises (Tahap 1 & 2, 2 IMSI/iterasi = 60 sampel) dan **10 iterasi** pada AKS (Tahap 3, 2 IMSI/iterasi = 20 sampel) — perbedaan jumlah iterasi dicatat sebagai keterbatasan pada Sub-bab 3.7.

**Catatan independensi sampel**: kedua IMSI diukur dari satu pod UERANSIM yang sama pada tiap iterasi *restart*, sehingga data lebih tepat diperlakukan sebagai *cluster* berpasangan (bukan sampel i.i.d.) — pertimbangan ini mendasari pemilihan uji statistik nonparametrik pada Sub-bab 3.6.

### 3.5.2 Throughput Data-Plane

Throughput diukur menggunakan `iperf3` (`scripts/measure_throughput.py`/`measure_throughput_aks.py`), dari sisi *client* di dalam pod UE (disatukan/*bound* ke antarmuka `uesimtun0`, yaitu antarmuka tunnel PDU session UE) menuju *server* `iperf3` yang di-*deploy* dalam namespace yang sama (`configs/iperf3-server-aks.yaml`; dikecualikan dari *mesh* Istio karena bukan bagian arsitektur SBA yang diuji). Setiap iterasi berdurasi 10 detik, diulang 10 kali (bare-metal) atau 10 kali (AKS) per kondisi. Metrik yang dicatat: *throughput* terkirim (`mbps_sent`), *throughput* diterima (`mbps_received`), dan jumlah retransmisi TCP.

### 3.5.3 Utilisasi CPU dan RAM

Utilisasi sumber daya diukur melalui *query* langsung ke **Prometheus HTTP API** (`scripts/measure_resource_usage.py`/`measure_resource_usage_aks.py`), menggunakan metrik `container_cpu_usage_seconds_total` (dirata-ratakan sebagai *rate* per detik, dikonversi ke *millicore*) dan `container_memory_working_set_bytes` (dikonversi ke MiB), per kontainer per pod, selama jendela waktu yang bertepatan dengan 10 siklus *restart* UE (sebagai representasi beban kerja normal, bukan beban puncak buatan). Pemisahan kontainer `istio-proxy` dari kontainer NF itu sendiri pada setiap pod memungkinkan atribusi overhead secara spesifik terhadap *sidecar* Envoy, terpisah dari proses NF Open5GS yang diamankannya.

### 3.5.4 Load Sweep UE Konkuren On-Premises

Sebagai pengukuran tambahan, beban attach konkuren dinaikkan pada 1, 2, 4, 8, 16, dan 32 UE, pada kondisi baseline serta SBI service-mesh dengan mTLS PERMISSIVE. Untuk setiap kombinasi beban-kondisi dilakukan 20 run; satu run adalah satu batch attach serentak dan menjadi unit replikasi statistik. Data beban 1–16 dikumpulkan pada sesi `20260922-130816`, sedangkan 32 UE dikumpulkan pada sesi terpisah `20260923-141752`. Pemisahan sesi ini dicatat sebagai keterbatasan saat menafsirkan perbandingan antartingkat beban.

Latency Registration, PDU Session, dan total attach dihitung dari log UERANSIM untuk setiap UE, lalu median, p95, dan p99 diringkas di dalam run. CPU dan RAM container diambil satu kali dengan `kubectl top` setelah attach dalam run, kemudian dijumlahkan dan dipisahkan menjadi aplikasi 10 NF SBI, 10 sidecar Istio, MongoDB, UPF, serta WebUI. Karena merupakan snapshot pasca-run, angka resource bukan puncak selama proses attach. Coverage mTLS dilaporkan hanya sebagai hitungan agregat yang dihasilkan parser log Envoy historis; log mentah tidak tersimpan sehingga hitungan itu tidak dapat divalidasi ulang atau dipisahkan dari trafik latar belakang.

---

## 3.6 Teknik Analisis Data

Untuk setiap metrik latensi, dilaporkan statistik deskriptif (rata-rata, median/p50, persentil ke-95 dan ke-99, minimum, maksimum) sebagai gambaran distribusi lengkap, mengingat p95/p99 relevan langsung terhadap kepatuhan SLA dan *tail latency* yang menjadi salah satu arah hipotesis penelitian (Bab 1.3, poin 3).

Signifikansi statistik perbedaan antara kondisi tanpa Zero Trust dan dengan mTLS diuji menggunakan **uji Mann-Whitney U** (nonparametrik), bukan *uji-t* (parametrik), dengan dua pertimbangan: (a) data latensi *cold-attach* umumnya berdistribusi condong (*skewed*) dengan kemungkinan *outlier* di ekor atas, dan (b) sebagaimana dicatat pada Sub-bab 3.5.1, sampel bukan sepenuhnya independen (*cluster* berpasangan per iterasi *restart*) — Mann-Whitney U lebih toleran terhadap kedua kondisi ini dibanding uji parametrik yang mengasumsikan normalitas dan independensi penuh. *Effect size* dilaporkan menggunakan **korelasi *rank-biserial*** (*r*), untuk mengukur besar perbedaan secara terstandardisasi, bukan hanya signifikansi.

Untuk eksperimen awal lintas platform, unit analisis utama adalah **overhead relatif** (persentase perubahan mean/median akibat mTLS) pada tiap platform. Untuk load sweep on-premises, unit analisis adalah run, bukan UE individual: median/p95/p99 latency per-run dibandingkan antar-run, dengan CI 95% percentile bootstrap 20.000 resample. Selisih dan overhead relatif mTLS terhadap baseline dihitung per tingkat beban dengan resampling run secara terpisah pada tiap kondisi. Keberhasilan semua UE dalam satu run juga dilaporkan sebagai proporsi run sukses dan CI Wilson 95%; pengulangan bootstrap atas proporsi yang semuanya 100% saja akan menghasilkan CI degenerat dan tidak menggambarkan ketidakpastian kegagalan. Analisis load sweep bersifat deskriptif-empiris; enam titik beban tidak dipaksakan mengikuti model linear/kuadratik dan CI per titik tidak dikoreksi untuk perbandingan berganda.

---

## 3.7 Keterbatasan Metodologis

Sub-bab ini mendokumentasikan keterbatasan desain penelitian secara eksplisit dan transparan, konsisten dengan sikap metodologis yang telah dinyatakan pada Bab 1.6 poin 3 — keterbatasan yang ditemukan diperlakukan sebagai bagian dari temuan penelitian, bukan disembunyikan.

1. **Spesifikasi *hardware* tidak identik antar platform** (Sub-bab 3.3.2): *node* AKS (4 vCPU) lebih kecil dari host on-premises (6 vCPU) karena keterbatasan kuota *subscription* trial, menyimpang dari rencana awal yang merekomendasikan penyamaan spesifikasi. Perbandingan nilai *overhead relatif* (Sub-bab 3.6) dipilih sebagai unit analisis utama justru untuk memitigasi keterbatasan ini.
2. **Cakupan mTLS tidak 100%** (Sub-bab 3.2.3): mode PERMISSIVE dan keterbatasan *service discovery* berbasis pod IP menyebabkan sebagian jalur komunikasi NF-ke-NF (termasuk jalur kritis autentikasi UE, AMF→SCP→AUSF) tetap berjalan sebagai *plaintext* melalui `PassthroughCluster`, meski tetap melewati sidecar Envoy. Implikasinya, overhead yang terukur adalah overhead sistem *service mesh* secara keseluruhan (termasuk *hop* proxy tambahan untuk trafik yang akhirnya tetap *plaintext*), bukan overhead kriptografi mTLS murni dalam arti sempit.
3. **Independensi sampel**: sebagaimana dicatat pada Sub-bab 3.5.1, data latensi adalah *cluster* berpasangan (2 IMSI per iterasi *restart* dari 1 pod UE yang sama), bukan sampel i.i.d. penuh — dimitigasi melalui pemilihan uji nonparametrik (Sub-bab 3.6), namun tetap dicatat sebagai batasan interpretasi.
4. **Jumlah iterasi tidak sama antar platform**: 30 iterasi (bare-metal, Tahap 1 & 2) vs 10 iterasi (AKS, Tahap 3) — perbedaan ini disebabkan pertimbangan biaya *cloud* (biaya *compute* AKS berjalan selama *cluster* aktif), namun jumlah sampel AKS (n=20 per kondisi) tetap memenuhi ambang minimum untuk uji Mann-Whitney U yang valid.
5. **Sesi pengukuran tunggal**: baik on-premises maupun AKS diukur dalam satu sesi berkelanjutan per platform, bukan diulang pada waktu/hari berbeda untuk menangkap variabilitas temporal (mis. *noisy neighbor* pada AKS pada jam sibuk yang berbeda-beda). Host on-premises juga bukan mesin yang didedikasikan khusus untuk eksperimen.
6. **Skala dan sesi load sweep**: load sweep on-premises telah menguji 1–32 UE konkuren dengan 20 run per kondisi dan beban, tetapi tetap merupakan skala laboratorium, bukan skala deployment produksi. Titik 32 UE diambil pada sesi berbeda dari 1–16 UE, sehingga perbandingan 16→32 berpotensi dipengaruhi drift waktu/host. Pengujian beban ini hanya dilakukan on-premises; hasilnya tidak menyatakan pola beban pada AKS.
7. **Resolusi pengukuran resource dan audit coverage**: untuk load sweep, CPU/RAM diambil sebagai satu snapshot `kubectl top` setelah attach, bukan sampling sepanjang run; beban puncak dapat terlewat. Raw log Envoy tidak diarsipkan pada kampanye historis, sehingga persentase coverage parser tidak dapat direproduksi, dideduplikasi, atau divalidasi independen. Coverage karena itu tidak digunakan untuk menyimpulkan perubahan keamanan terhadap tingkat beban.
8. **Perbedaan versi chart Helm Open5GS** antara Tahap 1/2 (v2.2.0) dan Tahap 3 (v2.3.4) — disebabkan repositori chart klasik yang dipakai pada Tahap 1/2 sudah tidak tersedia (dipensiunkan pihak pengembang, dipindah ke registri OCI) menjelang eksekusi Tahap 3. Konfigurasi *values* inti (slice, subscriber, DNN) tetap disamakan secara manual di seluruh tahap.
