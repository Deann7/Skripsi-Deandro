# BAB 1 PENDAHULUAN

*Draft — mengikuti sistematika UI (lihat `Referensi/Data-Skripsi-main/SLR-ZeroTrust-5G-AKS/` dan `reports/` untuk sumber data). Status: draft awal, perlu direview pembimbing.*

## 1.1 Latar Belakang

Arsitektur 5G Core mengadopsi paradigma *Service-Based Architecture* (SBA). Setiap *Network Function* (NF) — seperti AMF, SMF, AUSF, UDM, dan NRF — saling berkomunikasi melalui antarmuka berbasis HTTP/2 (*Service-Based Interface*, SBI), bukan lagi antarmuka *point-to-point* yang kaku seperti pada generasi jaringan seluler sebelumnya [1]. Fleksibilitas ini membuat 5G Core secara alami cocok dijalankan di atas platform *cloud-native* seperti Kubernetes, memungkinkan operator telekomunikasi mengelola siklus hidup NF menggunakan praktik DevOps modern serta memanfaatkan elastisitas platform cloud publik maupun on-premises.

Migrasi ke platform cloud ini bukan sekadar wacana teknis, melainkan tren industri yang terdokumentasi. GSMA Intelligence mencatat bahwa dari lebih dari 350 operator yang telah meluncurkan jaringan 5G, mayoritas masih mengoperasikan *core* generasi sebelumnya, namun proyeksi menunjukkan 5,6 miliar koneksi 5G pada tahun 2030 dengan 65% di antaranya menggunakan 5G *Standalone* yang membutuhkan *core* *dedicated* [2] — dorongan yang membuat evaluasi platform *deployment*, termasuk *managed cloud* seperti Azure Kubernetes Service (AKS), menjadi semakin relevan bagi operator. Namun demikian, keamanan tetap menjadi penghambat utama adopsi *public cloud* oleh industri telekomunikasi: survei Telecoms.com menemukan lebih dari empat dari lima responden industri telko khawatir terhadap aspek keamanan ketika menjalankan aplikasi telko di *public cloud* [3], dan survei Nokia bersama GlobalData (2022) terhadap 50 penyedia layanan komunikasi melaporkan bahwa hampir tiga dari empat operator 5G mengalami hingga enam insiden keamanan dalam satu tahun terakhir [4].

Model komunikasi antar-NF yang terbuka pada SBA memperluas permukaan serangan (*attack surface*) jaringan inti. 3GPP TS 33.501 mensyaratkan proteksi *mutual authentication* dan enkripsi pada antarmuka SBI [5], dan tren industri mengarah pada penerapan prinsip **Zero Trust Architecture (ZTA)** — di mana setiap komunikasi antar-NF diverifikasi dan dienkripsi secara eksplisit, tidak lagi mengandalkan asumsi bahwa jaringan internal secara inheren aman ("*never trust, always verify*"). Salah satu mekanisme implementasi ZTA yang umum pada infrastruktur Kubernetes adalah *service mesh* (mis. Istio) yang menerapkan **mutual TLS (mTLS)** secara transparan pada seluruh trafik antar-*pod*, tanpa memerlukan modifikasi kode aplikasi NF.

Penerapan mTLS bukan tanpa biaya. Setiap koneksi memerlukan *handshake* kriptografi tambahan, dan pada implementasi *service mesh* berbasis *sidecar* seperti Istio, setiap paket harus melalui proses *proxy* (Envoy) tambahan di kedua sisi komunikasi. Pada konteks 5G Core, metrik seperti waktu *UE Registration* dan *PDU Session Establishment* memiliki batas toleransi laten yang ketat untuk pengalaman pengguna dan kepatuhan SLA operator. Overhead performa akibat mTLS karena itu berpotensi menjadi *trade-off* yang signifikan terhadap keamanan yang diperoleh.

*Trade-off* ini menjadi lebih kompleks ketika mempertimbangkan platform *deployment*. Operator telekomunikasi semakin banyak mengevaluasi migrasi 5G Core dari infrastruktur *on-premises* ke platform Kubernetes terkelola (*managed*) di cloud publik seperti AKS, yang menjanjikan elastisitas dan pengurangan beban operasional, namun juga memperkenalkan lapisan virtualisasi jaringan (CNI berbasis cloud), potensi *noisy neighbor*, dan karakteristik infrastruktur yang berbeda dari *cluster bare-metal* yang sepenuhnya dikontrol operator. Atalay dkk. (2023) menunjukkan bahwa evaluasi kinerja 5G Core pada *public cloud* (AWS) baru mulai dilakukan oleh komunitas riset, namun penelitian tersebut murni berfokus pada kinerja jaringan tanpa menyertakan pengukuran terhadap mekanisme keamanan Zero Trust atau mTLS [6]. Dengan demikian, belum jelas apakah overhead Zero Trust/mTLS pada 5G Core SBA bersifat konstan lintas platform, atau justru berinteraksi secara berbeda dengan karakteristik infrastruktur cloud versus on-premises.

Kajian literatur sistematis yang dilakukan sebagai bagian dari penelitian ini (lihat `Referensi/Data-Skripsi-main/SLR-ZeroTrust-5G-AKS/SLR-Dokumentasi-Gap-Analysis.md`) mengidentifikasi bahwa pengukuran overhead Zero Trust pada 5G Core berbasis Kubernetes telah divalidasi metodologinya oleh Kulkarni dan Fahmy (2024, 2025) [7][8] dari Purdue University — pertama pada makalah IEEE MILCOM 2024 [7], kemudian pada disertasi doktoral Kulkarni (2025) [8] — yang mengukur waktu *UE Registration*, *PDU Session Establishment*, serta utilisasi CPU/memori pada perbandingan sistem keamanan Zero Trust kustom (ZTX-SEM) terhadap Istio, di atas *cluster* Kubernetes tunggal (CloudLab, *bare-metal*). Studi tersebut tidak melibatkan dimensi perbandingan platform cloud sama sekali. Sebaliknya, studi-studi yang membandingkan platform cloud dengan on-premises (Straesser et al., 2023 [9]; Cardas et al., 2025 [10]; Khan, 2024 [11]) tidak menyentuh konteks 5G Core maupun dimensi keamanan Zero Trust. Tidak ditemukan satu pun studi yang memenuhi ketiga dimensi sekaligus — perbandingan platform (AKS vs on-premises), konteks 5G Core SBA, dan pengukuran overhead ZT/mTLS — menjadikan irisan ini sebagai kesenjangan penelitian yang valid dan spesifik.

Kombinasi tren migrasi ke cloud, kekhawatiran keamanan yang belum diimbangi bukti empiris tentang biaya kinerjanya, dan kesenjangan literatur di atas menjadi dasar penelitian ini: mengukur secara kuantitatif berapa besar biaya kinerja yang harus ditanggung ketika Zero Trust/mTLS diterapkan pada 5G Core SBA, dan apakah biaya tersebut berbeda antara platform *managed cloud* dan on-premises.

## 1.2 Rumusan Masalah

**Pertanyaan penelitian utama:**

Bagaimana perbandingan *trade-off* kinerja (latensi prosedural, overhead CPU/RAM) dan keamanan Zero Trust berbasis mTLS pada 5G Core Service-Based Architecture yang dijalankan di Azure Kubernetes Service (AKS) dibandingkan dengan Kubernetes on-premises pada spesifikasi yang setara?

**Sub-pertanyaan penelitian:**

1. Seberapa besar overhead performa yang ditimbulkan oleh penerapan Zero Trust/mTLS pada SBA, dan apakah perbedaan tersebut signifikan secara statistik?
2. Apakah besar overhead tersebut berbeda antara platform AKS dan on-premises, dan faktor apa (mis. arsitektur jaringan CNI, virtualisasi, mekanisme *service discovery*) yang mendorong perbedaan tersebut?
3. Apakah *trade-off* keamanan terhadap performa ini bersifat signifikan secara arsitektural, atau masih berada dalam batas toleransi untuk keputusan *deployment* praktis?

*(Catatan: dirumuskan berdasarkan kajian literatur sistematis — lihat `Referensi/Data-Skripsi-main/SLR-ZeroTrust-5G-AKS/SLR-Dokumentasi-Gap-Analysis.md` Bagian 1 untuk penilaian kelayakan FINER.)*

## 1.3 Hipotesis Penelitian

Hipotesis intuitif bahwa AKS akan mengalami penambahan latensi dan overhead resource dibandingkan on-premises dinilai terlalu dangkal untuk dijadikan hipotesis penelitian — apabila terbukti benar, hasil eksperimen hanya akan mengonfirmasi dugaan umum tanpa memberikan temuan baru. Penelitian ini karena itu dirumuskan sebagai pertanyaan terbuka dengan arah yang tidak dapat ditebak sepenuhnya sebelum eksperimen dijalankan:

**Apakah penurunan kinerja akibat penerapan mTLS pada AKS bersifat linear terhadap peningkatan beban, ataukah justru non-monoton dengan titik *crossover* tertentu, dan apakah overhead yang muncul benar-benar bersumber dari proses kriptografi mTLS itu sendiri atau dari lapisan virtualisasi jaringan bawaan cloud?**

Tiga arah temuan yang mungkin muncul, beserta implikasinya, adalah sebagai berikut:

1. **Salah atribusi sumber overhead.** Overhead yang selama ini diasumsikan berasal dari komputasi kriptografi mTLS bisa jadi justru lebih besar disebabkan oleh lapisan virtualisasi jaringan (CNI *overlay*/VNET) atau mekanisme injeksi *sidecar* pada AKS. Apabila terbukti, temuan ini mengubah arah rekomendasi mitigasi dari pemilihan algoritma kriptografi menjadi optimalisasi konfigurasi jaringan.
2. **Titik *crossover*, bukan penurunan kinerja yang konsisten.** Pada beban rendah hingga menengah, AKS berpotensi menunjukkan kinerja setara atau lebih baik dibandingkan on-premises karena dukungan *hardware offload* bawaan Azure, dan baru mengalami penurunan setelah melewati ambang beban tertentu akibat efek *multi-tenancy*. Apabila terbukti, temuan ini membalikkan asumsi umum bahwa cloud publik selalu lebih lambat.
3. **Disparitas antara latensi rata-rata dan latensi ekor (*tail latency*).** Latensi rata-rata pada kedua platform berpotensi tetap berada dalam batas toleransi standar 3GPP, sementara variabilitas atau *tail latency* (persentil ke-95/ke-99) pada AKS melonjak signifikan akibat *noisy neighbor* pada infrastruktur bersama — aspek yang menentukan kepatuhan SLA maupun kelayakan *slice* URLLC adalah konsistensi latensi, bukan semata-mata nilai rata-rata.

Ketiga arah temuan ini bersifat saling lepas dan tidak dapat dipastikan hasilnya sebelum eksperimen dijalankan, sehingga diharapkan memberikan kontribusi yang lebih substantif dibandingkan sekadar konfirmasi terhadap dugaan awal.

## 1.4 Tujuan Penelitian

Selaras dengan rumusan masalah, tujuan penelitian ini adalah:

1. Mengukur latensi prosedural (waktu *UE Registration* dan *PDU Session Establishment*) pada 5G Core SBA tanpa dan dengan Zero Trust/mTLS berbasis Istio, pada cluster Kubernetes on-premises dan AKS.
2. Mengukur overhead utilisasi CPU dan RAM yang ditimbulkan oleh *sidecar* Envoy (Istio) terhadap Network Function 5G Core, pada kedua platform.
3. Memverifikasi apakah overhead Zero Trust/mTLS pada *control plane* (SBI) berdampak pada throughput *data plane* (N3/N6), mengingat UPF berada di luar cakupan *mesh*.
4. Menguji signifikansi statistik dari overhead yang terukur (uji nonparametrik, mengingat karakteristik data — lihat `reports/tahap1-baseline.md` Bagian 6 dan `reports/tahap2-mtls.md` Bagian 5).
5. Membandingkan besar overhead Zero Trust/mTLS antara platform on-premises dan AKS, untuk mengidentifikasi apakah *trade-off* ini bersifat konsisten lintas platform atau dipengaruhi karakteristik infrastruktur cloud.
6. Mendokumentasikan tantangan implementasi praktis penerapan Istio mTLS pada arsitektur 5G Core berbasis Open5GS, termasuk keterbatasan yang ditemukan (lihat `reports/tahap2-mtls.md` Bagian 3 dan 6).

## 1.5 Manfaat Penelitian

1. **Bagi operator telekomunikasi**: memberikan data empiris kuantitatif untuk mendukung keputusan *deployment* 5G Core — baik soal platform (on-premises vs cloud) maupun tingkat penerapan Zero Trust — dengan pemahaman *trade-off* performa yang jelas, bukan asumsi vendor.
2. **Bagi peneliti dan akademisi**: memperluas metodologi pengukuran overhead Zero Trust pada 5G Core SBA (Kulkarni & Fahmy, 2024, 2025) ke dimensi perbandingan platform cloud vs on-premises yang belum pernah dieksplorasi, sekaligus mendokumentasikan tantangan integrasi praktis Istio dengan Open5GS (mis. temuan soal *service discovery* berbasis pod IP vs nama Service Kubernetes) yang dapat menjadi rujukan bagi implementasi serupa.
3. **Bagi komunitas open-source Open5GS/UERANSIM/Istio**: seluruh konfigurasi, *runbook*, dan kendala teknis yang ditemukan didokumentasikan secara terbuka (lihat repositori penelitian), termasuk perbaikan atas beberapa *bug* konfigurasi pada chart Helm yang digunakan.

## 1.6 Ruang Lingkup Penelitian

1. **5G Core**: Open5GS (mode 5G *Standalone*/SA), dengan Network Function AMF, AUSF, BSF, NRF, NSSF, PCF, SCP, SMF, UDM, UDR, UPF, MongoDB (subscriber DB), dan WebUI.
2. **Simulasi RAN**: UERANSIM (mode RF-simulation), 2 UE simulasi dengan slice S-NSSAI tunggal (SST=1, SD=0x111111).
3. **Zero Trust/mTLS**: diimplementasikan menggunakan Istio *service mesh*, dengan cakupan *mesh* dibatasi pada Network Function yang berkomunikasi via SBI (HTTP/2) — UPF, MongoDB, WebUI, dan komponen RAN (gNB/UE) berada di luar cakupan *mesh* karena menggunakan protokol non-HTTP (GTP-U, PFCP, RF-simulation). **Mode PeerAuthentication yang digunakan adalah PERMISSIVE, bukan STRICT** — keterbatasan ini ditemukan bersifat struktural pada arsitektur *service discovery* Open5GS (registrasi NF ke NRF menggunakan pod IP langsung, bukan nama Service Kubernetes) dan didokumentasikan secara eksplisit sebagai bagian dari temuan penelitian, bukan disembunyikan sebagai kegagalan eksperimen (lihat `reports/tahap2-mtls.md` Bagian 3 dan 6).
4. **Platform**: (a) Kubernetes on-premises *single-node* (k3s, *bare-metal*), (b) Azure Kubernetes Service (AKS) *single-node pool* yang **direncanakan** pada spesifikasi *vCPU*/RAM sedekat mungkin dengan (a) — lihat `reports/tahap3-aks-plan.md` untuk detail keputusan spesifikasi node. Realisasi akhir menyimpang dari rencana ini karena keterbatasan kuota *subscription* (AKS 4 vCPU vs on-premises 6 vCPU); dampaknya terhadap validitas perbandingan dibahas transparan pada Bab 3.3.2 dan 3.7.
5. **Metrik evaluasi**: latensi prosedural (waktu Registration, waktu PDU Session Establishment), utilisasi CPU dan RAM per Network Function, dan throughput data-plane (via `iperf3` melalui tunnel PDU session UE) sebagai pembanding — untuk memverifikasi apakah overhead Zero Trust pada *control plane* (SBI) merembet ke *user plane* (N3/N6 GTP-U) atau tidak, mengingat UPF sengaja berada di luar cakupan *mesh* Istio (lihat Bagian 1.5 poin 3).
6. **Batasan teknis**: pengujian dilakukan pada skala laboratorium (2 UE simulasi per platform), bukan pada skala *deployment* produksi. Evaluasi tidak mencakup analisis keamanan siber tingkat lanjut (mis. pengujian penetrasi terhadap *service mesh*), hanya pengukuran overhead performa akibat penerapan mTLS.

## 1.7 Sistematika Penulisan

Laporan Tugas Akhir ini disusun ke dalam lima bab utama:

1. **Bab 1 Pendahuluan**: menyajikan latar belakang, rumusan masalah, tujuan, manfaat, ruang lingkup, dan sistematika penulisan.
2. **Bab 2 Tinjauan Pustaka**: menguraikan landasan teori mengenai 5G Core SBA, Zero Trust Architecture, mTLS dan *service mesh* (Istio), serta kajian pustaka sistematis terhadap penelitian-penelitian sejenis, diakhiri dengan pemetaan posisi penelitian ini terhadap literatur yang ada.
3. **Bab 3 Metodologi Penelitian**: menjelaskan desain eksperimen, arsitektur sistem yang diuji, prosedur pengukuran, serta lingkungan pengembangan dan pengujian pada kedua platform (on-premises dan AKS).
4. **Bab 4 Eksperimen dan Analisis**: memaparkan hasil pengukuran latensi dan resource usage pada kedua platform, dengan dan tanpa Zero Trust/mTLS, beserta analisis statistik dan pembahasan *trade-off* yang ditemukan.
5. **Bab 5 Penutup**: merangkum kesimpulan yang menjawab rumusan masalah, serta saran pengembangan untuk penelitian lanjutan.
