# BAB 2 TINJAUAN PUSTAKA

*Draft — mengikuti sistematika UI. Sumber utama: `Referensi/Data-Skripsi-main/SLR-ZeroTrust-5G-AKS/SLR-Dokumentasi-Gap-Analysis.md` (kajian literatur 16 sumber inti + tambahan, mengikuti alur PRISMA; berkas PDF sumber tersedia di `Referensi/Data-Skripsi-main/SLR-ZeroTrust-5G-AKS/papers/`). Status: draft awal, perlu direview pembimbing. Nomor sitasi [12]-[13] mengikuti nomor pada matriks literatur SLR; [1] ke atas adalah rujukan standar/fondasi dan sumber tambahan yang ditemukan setelah SLR awal — seluruh nomor akan disatukan dan diurutkan ulang saat Daftar Pustaka final disusun.*

Bab ini memaparkan landasan teoretis dan kajian pustaka yang menjadi fondasi penelitian trade-off kinerja dan keamanan Zero Trust berbasis mTLS pada 5G Core Service-Based Architecture. Pembahasan diorganisasikan ke dalam tiga bagian utama. Pertama, Sub-bab 2.1 menguraikan landasan teori yang mencakup arsitektur 5G Core, prosedur signaling utama, konsep Zero Trust Architecture, mutual TLS, *service mesh* Istio, serta perbedaan platform Kubernetes on-premises dan *managed cloud*. Kedua, Sub-bab 2.2 menyajikan kajian pustaka sistematis terhadap sumber-sumber yang relevan dengan topik penelitian. Ketiga, Sub-bab 2.3 memetakan posisi penelitian ini terhadap literatur yang ditemukan, sekaligus mengidentifikasi kesenjangan penelitian yang menjadi justifikasi kontribusi karya ini.

**Catatan keterbatasan metodologi**: pencarian literatur pada Sub-bab 2.2 dilakukan melalui penelusuran bertahap di sumber terbuka (termasuk arXiv) dan belum melalui akses langsung ke basis data akademik berlangganan seperti Scopus, Web of Science, atau IEEE Xplore. Kajian ini karena itu diperlakukan sebagai kajian literatur pendahuluan (*preliminary scoping review*) yang memadai untuk justifikasi kesenjangan penelitian pada tahap skripsi ini, bukan tinjauan sistematis (SLR) penuh untuk keperluan publikasi jurnal. Seluruh berkas PDF sumber yang dikutip telah diperoleh dan dapat diverifikasi langsung (lihat `Referensi/Data-Skripsi-main/SLR-ZeroTrust-5G-AKS/papers/`).

---

## 2.1 Landasan Teori

### 2.1.1 5G Core dan Service-Based Architecture (SBA)

5G Core (5GC) adalah komponen jaringan inti pada sistem 5G yang bertanggung jawab atas fungsi kontrol seperti autentikasi pelanggan, manajemen mobilitas, manajemen sesi, dan penegakan kebijakan, terpisah dari *Radio Access Network* (RAN) yang menangani transmisi radio antara perangkat pengguna (UE) dan menara akses (gNB) [1]. Berbeda dari generasi jaringan seluler sebelumnya yang menggunakan antarmuka *point-to-point* khusus protokol (mis. Diameter pada 4G EPC), 5G Core mengadopsi **Service-Based Architecture (SBA)**: setiap komponen fungsional, disebut **Network Function (NF)**, mengekspos dan mengonsumsi layanan melalui antarmuka HTTP/2 yang seragam, disebut **Service-Based Interface (SBI)** [1]. Desain ini secara eksplisit dirancang agar 5G Core dapat diimplementasikan sebagai kumpulan *microservices* yang berjalan di atas platform *cloud-native* seperti Kubernetes, selaras dengan prinsip *cloud-native network function* (CNF) yang menjadi arah utama modernisasi infrastruktur telekomunikasi.

**[Gambar 2.1 — Arsitektur 5G Core Service-Based Architecture]**
*Saran isi: diagram bintang (star topology) khas SBA 5G — satu bus/jalur horizontal di tengah bertuliskan "Service-Based Interface (SBI, HTTP/2)", dengan seluruh NF (AMF, AUSF, UDM, UDR, NRF, NSSF, PCF, SMF, BSF, SCP) digambarkan sebagai kotak yang terhubung ke bus tersebut. UPF digambar terpisah di bawah, terhubung ke SMF via N4 (PFCP) dan ke gNB/internet via N3/N6 (GTP-U) — untuk menekankan bahwa UPF secara arsitektural berada di jalur data plane yang terpisah dari SBI. Referensi visual: diagram resmi 3GPP TS 23.501 Figure 4.2.3-1 (versi disederhanakan untuk NF yang benar-benar dipakai di penelitian ini).*

Network Function yang relevan dengan penelitian ini beserta perannya diringkas pada Tabel 2.1.

**Tabel 2.1 — Network Function 5G Core yang Digunakan dalam Penelitian**

| NF | Nama Lengkap | Fungsi |
|---|---|---|
| AMF | Access and Mobility Management Function | Menangani sinyal NAS dari UE, manajemen registrasi dan mobilitas |
| AUSF | Authentication Server Function | Menjalankan prosedur autentikasi 5G-AKA terhadap UE |
| UDM | Unified Data Management | Mengelola data dan kredensial pelanggan |
| UDR | Unified Data Repository | Penyimpanan data pelanggan yang diakses UDM/PCF |
| NRF | NF Repository Function | Registrasi dan penemuan (*discovery*) layanan antar-NF |
| NSSF | Network Slice Selection Function | Pemilihan *network slice* (S-NSSAI) untuk UE |
| PCF | Policy Control Function | Penegakan kebijakan jaringan dan sesi |
| SMF | Session Management Function | Manajemen siklus hidup PDU Session |
| BSF | Binding Support Function | Pemetaan sesi ke instance PCF yang menanganinya |
| SCP | Service Communication Proxy | Proksi komunikasi antar-NF, mendukung *indirect communication* |
| UPF | User Plane Function | Penerusan trafik data pengguna (data plane), di luar SBI |

### 2.1.2 Service-Based Interface (SBI) dan Mekanisme Discovery

Komunikasi antar-NF melalui SBI mengikuti pola arsitektur *RESTful*, menggunakan HTTP/2 sebagai protokol transport dan JSON sebagai format payload [1]. Setiap NF dapat menemukan NF lain melalui dua mekanisme: **komunikasi langsung** (NF memanggil NRF untuk mendapatkan alamat NF target, lalu memanggilnya langsung) atau **komunikasi tidak langsung** melalui SCP, di mana SCP menangani *discovery* dan *routing* atas nama NF pemanggil. Implementasi Open5GS yang digunakan pada penelitian ini menggunakan pola komunikasi tidak langsung melalui SCP untuk sebagian besar interaksi (lihat Bab 3).

Poin krusial yang relevan langsung dengan temuan penelitian ini (lihat `reports/tahap2-mtls.md` Bagian 3 dan 6): standar 3GPP tidak menetapkan secara ketat bagaimana implementasi tertentu merepresentasikan "alamat" sebuah NF instance saat registrasi ke NRF — dapat berupa *fully qualified domain name* (FQDN) atau alamat IP langsung. Pilihan implementasi ini berdampak signifikan terhadap kompatibilitas dengan *service mesh* berbasis Kubernetes seperti Istio, yang secara desain mengasosiasikan kebijakan *routing* dan keamanan dengan objek Service Kubernetes (yang diidentifikasi via DNS name), bukan dengan alamat IP Pod secara langsung.

### 2.1.3 Prosedur UE Registration dan PDU Session Establishment

Dua prosedur signaling yang menjadi metrik utama penelitian ini didefinisikan oleh 3GPP TS 23.502 [14]:

- **Registration Procedure**: prosedur di mana UE mendaftarkan dirinya ke jaringan melalui AMF. Melibatkan pertukaran pesan NAS (*Non-Access Stratum*) antara UE dan AMF, serta pemanggilan berantai AMF→AUSF (autentikasi 5G-AKA), AUSF→UDM (pengambilan *authentication vector*), AMF→UDM (registrasi konteks), dan AMF→NSSF (validasi *slice*). Prosedur ini menghasilkan konteks UE yang valid di jaringan (status *registered*).
- **PDU Session Establishment Procedure**: prosedur pembentukan sesi data setelah registrasi berhasil. AMF meneruskan permintaan ke SMF, SMF berinteraksi dengan PCF (kebijakan) dan UPF (via protokol PFCP pada N4) untuk membentuk *tunnel* data, menghasilkan alokasi alamat IP dan aktivasi *user plane*.

![Gambar 2.2 — Diagram Sekuens Registration dan PDU Session Establishment](figures/gambar-2.2-sequence.png)

Gambar 2.2 menunjukkan urutan pesan utama pada kedua prosedur, dari `RRC Setup Request` hingga `Registration Accept` (rentang pengukuran `reg_latency_ms`), dilanjutkan `PDU Session Establishment Request` hingga `PDU Session Establishment Accept` (rentang pengukuran `pdu_latency_ms`) — definisi ini identik dengan yang diimplementasikan pada `scripts/measure_attach_latency.py` dan dijustifikasi lebih lanjut pada Bab 3.

Kedua prosedur ini dipilih sebagai metrik utama karena (a) merupakan prosedur yang paling sering terjadi secara operasional (setiap kali UE menyambung ulang ke jaringan), (b) sensitif terhadap latensi dari perspektif pengalaman pengguna, dan (c) merupakan metrik yang sama persis digunakan oleh Kulkarni & Fahmy [7][8], kelompok riset rujukan utama penelitian ini (lihat Bagian 2.2.6), sehingga hasil dapat diperbandingkan secara metodologis.

### 2.1.4 Zero Trust Architecture (ZTA)

Zero Trust Architecture adalah paradigma keamanan yang berangkat dari prinsip "*never trust, always verify*" — tidak ada entitas, baik di dalam maupun di luar batas jaringan tradisional, yang dipercaya secara *default* [15]. Ini adalah pergeseran dari model keamanan *perimeter-based* konvensional, yang mengasumsikan bahwa trafik di dalam batas jaringan (mis. dalam satu *data center* atau *cluster* yang sama) secara inheren aman. Kerangka acuan formal yang paling banyak dirujuk untuk ZTA adalah NIST Special Publication 800-207 [15], yang menetapkan prinsip inti: setiap permintaan akses harus diautentikasi dan diotorisasi secara eksplisit, tanpa memandang lokasi jaringan asal permintaan tersebut.

Dalam konteks 5G Core, penerapan ZTA relevan karena SBA memperluas permukaan serangan (*attack surface*) dibanding arsitektur generasi sebelumnya — komunikasi antar-NF yang berbasis HTTP generik, jika tidak diamankan, berpotensi disusupi jika satu NF (atau *pod* yang menjalankannya) berhasil dikompromikan, memungkinkan *lateral movement* penyerang ke NF lain yang secara implisit dipercaya. 3GPP TS 33.501 [5] mensyaratkan proteksi *mutual authentication* dan enkripsi pada SBI sebagai bagian dari kerangka keamanan 5G Core.

### 2.1.5 Mutual TLS (mTLS)

Transport Layer Security (TLS) standar mengautentikasi hanya satu arah: klien memverifikasi identitas server melalui sertifikat digital, namun server umumnya tidak memverifikasi identitas klien. **Mutual TLS (mTLS)** memperluas mekanisme ini menjadi verifikasi dua arah — baik klien maupun server saling menunjukkan dan memverifikasi sertifikat digital sebelum komunikasi terenkripsi dimulai [15]. Pada konteks komunikasi antar-NF, mTLS berarti setiap NF yang berinisiasi maupun menerima panggilan SBI wajib membuktikan identitasnya melalui sertifikat, menjadikan mTLS salah satu mekanisme implementasi ZTA yang paling umum diterapkan pada infrastruktur *microservices* [16][15].

Konsekuensi performa dari mTLS berasal dari dua sumber utama: (1) **overhead komputasi kriptografi** untuk operasi *handshake* (pertukaran kunci, verifikasi sertifikat) dan enkripsi/dekripsi payload berkelanjutan, dan (2) **overhead round-trip tambahan** untuk proses *handshake* itu sendiri sebelum data aplikasi dapat dikirim. Kedua sumber overhead ini yang diukur secara kuantitatif pada penelitian ini melalui peningkatan latensi (Bagian 2.1.3) dan utilisasi resource (Bagian 2.1.6).

### 2.1.6 Service Mesh dan Istio

**Service mesh** adalah lapisan infrastruktur khusus yang mengelola komunikasi antar-*service* dalam arsitektur *microservices*, umumnya diimplementasikan melalui pola **sidecar proxy**: sebuah proses proksi (paling umum Envoy) di-*deploy* berdampingan dengan setiap instance aplikasi (dalam satu Kubernetes Pod yang sama), dan seluruh trafik jaringan masuk/keluar aplikasi tersebut secara transparan dialihkan melalui proksi ini menggunakan intersepsi *iptables* [16]. Pola ini memungkinkan penerapan kebijakan keamanan, observability, dan *traffic management* tanpa memodifikasi kode aplikasi.

**Istio** adalah salah satu implementasi *service mesh* paling banyak diadopsi di ekosistem Kubernetes [16][17]. Komponen kontrolnya (`istiod`) mengelola *lifecycle* sertifikat untuk setiap *sidecar* Envoy dan mendistribusikan kebijakan keamanan, termasuk **`PeerAuthentication`** — sumber daya (*Custom Resource*) yang menentukan apakah trafik antar-*pod* wajib mTLS (**mode `STRICT`**) atau boleh menerima trafik plaintext maupun mTLS (**mode `PERMISSIVE`**). Studi benchmark oleh Bremler-Barr et al. (2024) [17] mendapati bahwa Istio mengonsumsi CPU 2–3× lebih besar dibanding *service mesh* generik lain (Linkerd, Kuma, Consul) pada beban kerja yang setara, namun mTLS itu sendiri (dibandingkan mode tanpa enkripsi pada mesh yang sama) tidak signifikan menambah latensi — overhead utamanya berasal dari pemrosesan proksi itu sendiri, bukan murni dari operasi kriptografi.

![Gambar 2.3 — Pola Sidecar Proxy pada Service Mesh Istio](figures/gambar-2.3-sidecar.png)

Gambar 2.3 mengilustrasikan mekanisme yang diuji di seluruh skripsi ini: aplikasi NF berkomunikasi dengan sidecar Envoy lokal secara plaintext (dalam batas Pod, via localhost), sementara komunikasi antar-sidecar lintas Pod dienkripsi mTLS secara transparan tanpa modifikasi kode aplikasi NF.

### 2.1.7 Kubernetes On-Premises vs Managed Cloud (Azure Kubernetes Service)

Kubernetes adalah platform orkestrasi container yang mengelola *deployment*, penskalaan, dan operasional aplikasi dalam bentuk container [9]. Terdapat dua model *deployment* utama yang relevan dengan penelitian ini:

- **On-premises (self-hosted)**: cluster Kubernetes dijalankan dan dikelola sepenuhnya oleh operator di infrastruktur fisik miliknya sendiri. Penelitian ini menggunakan **k3s**, distribusi Kubernetes ringan yang cocok untuk *deployment single-node* [9].
- **Managed cloud (Azure Kubernetes Service, AKS)**: penyedia cloud (dalam hal ini Microsoft Azure) mengelola *control plane* Kubernetes, sementara pengguna hanya perlu mengelola *node pool* (worker) [11].

Perbedaan mendasar antara kedua model ini yang berpotensi memengaruhi hasil pengukuran overhead Zero Trust mencakup: **Container Network Interface (CNI)** — mekanisme jaringan virtual yang berbeda implementasinya antara k3s (Flannel, digunakan pada penelitian ini) dan AKS (Azure CNI Overlay, digunakan pada penelitian ini — lihat Bab 3.3.2); **isolasi resource** — cluster on-premises memiliki akses eksklusif terhadap resource fisik host, sementara *node* di cloud publik berbagi *underlying hardware* dengan tenant lain (potensi *noisy neighbor*); dan **virtualisasi bertingkat** — *node* di AKS pada dasarnya adalah *virtual machine*, menambah satu lapisan virtualisasi dibanding *bare-metal* murni. Straesser et al. (2023) [9] adalah studi metodologis terdekat yang membandingkan *deployment self-hosted* versus *managed cloud* (Google Kubernetes Engine), meskipun tanpa dimensi keamanan — precedent metodologis ini yang diadaptasi pada penelitian ini dengan menambahkan dimensi Zero Trust/mTLS.

---

## 2.2 Studi Pustaka Penelitian Sejenis

Sub-bab ini menyajikan hasil kajian literatur sistematis (SLR) yang dilakukan mengikuti kerangka PRISMA, menghasilkan 16 sumber relevan setelah proses penyaringan dari 36 kandidat awal (metodologi pencarian lengkap tersedia di `Referensi/Data-Skripsi-main/SLR-ZeroTrust-5G-AKS/SLR-Dokumentasi-Gap-Analysis.md`). Studi-studi ini dikelompokkan ke dalam lima tema untuk memudahkan pemetaan terhadap penelitian ini.

### 2.2.1 Taksonomi dan Implementasi Zero Trust Architecture

Gambo dan Almulhem (2025) [12] menyusun tinjauan sistematis (SLR PRISMA) terhadap literatur ZTA periode 2016–2025, menghasilkan taksonomi domain aplikasi ZTA secara umum, namun tidak menyebut Kubernetes, konteks 5G, maupun AKS secara eksplisit — studi ini bersifat konseptual/taksonomis, bukan empiris.

Mushtaq, Mohsin, dan Mushtaq (2025) [18] melakukan SLR PRISMA yang lebih luas (74 studi, enam basis data akademik) terhadap implementasi dan tantangan ZTA lintas domain. Dari 74 studi tersebut, domain *mobile network* hanya mencakup 5 studi, dan tidak satu pun membahas Kubernetes atau *container orchestration* — menunjukkan bahwa irisan ZTA dengan infrastruktur cloud-native 5G masih jarang diteliti pada level SLR skala besar.

dos Santos (2025) [16] secara spesifik meninjau penerapan ZTA pada *cluster* Kubernetes (100 artikel disaring menjadi 11), menghasilkan peta jalan integrasi *tooling* ZT pada Kubernetes secara umum. Studi ini tidak menyinggung konteks 5G maupun AKS, dan tidak menyajikan data kuantitatif baru (bersifat SLR, bukan eksperimen).

### 2.2.2 Performa Service Mesh dan Overhead mTLS

Bremler-Barr et al. (2024) [17] melakukan *benchmark* eksperimental terhadap empat *service mesh* populer (Istio, Linkerd, Kuma, Consul) pada Kubernetes generik, mengukur latensi (p50/p90/p99), CPU, dan *throughput*. Temuan utamanya — Istio mengonsumsi CPU 2–3× lebih besar dari mesh lain, sementara mTLS sendiri tidak signifikan menambah latensi — menjadi rujukan pembanding langsung untuk hasil overhead CPU pada penelitian ini (lihat `reports/tahap2-mtls.md` Bagian 5.1).

Rodigari et al. (2021) [19] mengklaim sebagai studi *multi-cloud* pertama untuk performa *service mesh*, mengukur latensi dan overhead resource pada konteks multi-cloud generik (bukan platform on-premises vs cloud tunggal, dan bukan konteks 5G).

### 2.2.3 Zero Trust pada Konteks 5G

Rathi, Chopra, dan Rajput (2026) [20], dalam preprint arXiv dari Universitas Delhi dan coRAN Labs, mengusulkan skema *post-quantum identity-based TLS* untuk SBA 5G dan infrastruktur cloud-native, namun bersifat desain teoretis murni (tanpa *testbed*) tanpa validasi empiris.

Zhang, Zhang, dan Chen (2025) [21] menyajikan analisis kesenjangan konseptual antara teknik keamanan eksisting dan ZTA penuh pada konteks *5G Industrial Internet Collaboration Systems* — cakupannya adalah *Industrial Internet*/edge, bukan 5G Core SBA berbasis cloud-native.

Panda (2025) [13] melakukan analisis konseptual (*threat modeling* STRIDE) terhadap keamanan antarmuka kritis 5G dengan pendekatan Zero Trust, dan secara eksplisit menyatakan belum ditemukan penelitian yang secara spesifik membahas implementasi Zero Trust pada antarmuka kritis 5G — memperkuat klaim kesenjangan penelitian pada Bagian 2.3.

### 2.2.4 Perbandingan Platform Container Orchestration

Straesser et al. (2023) [9] mengusulkan pendekatan sistematis (COFFEE) untuk *benchmarking* Kubernetes vs Nomad, dan *self-hosted* vs Google Kubernetes Engine (GKE), mengukur *readiness time*, *removal time*, dan RTT jaringan. Studi ini menjadi *precedent* metodologis terdekat untuk desain perbandingan *self-hosted* vs *managed cloud* pada penelitian ini, meski tanpa dimensi keamanan.

Cardas et al. (2025) [10] membandingkan AWS EKS (*managed*) dengan Nomad (*self-hosted*), mendapati Nomad 20% lebih rendah latensi dan 3,6× lebih murah — tanpa dimensi keamanan.

Cicchiello (2021) [22], tesis magister di Politecnico di Torino, membangun model biaya multi-cloud (AWS, GCP, Azure, on-premises), berfokus pada ekonomi biaya (USD/jam), bukan performa maupun keamanan.

Straesser (2025) [23], disertasi PhD di Universitas Würzburg, adalah versi penuh dari studi COFFEE (No. 8 di atas) — menegaskan kematangan riset doktoral pada topik *benchmarking container orchestration*, namun tetap tidak menyentuh AKS, Zero Trust, atau 5G.

Khan (2024) [11], tesis magister KTH/Aalto, membandingkan AWS EKS dan Azure AKS melalui pipeline CI/CD otomatis — mendapati Azure 44% lebih cepat *deploy* namun EKS memiliki utilisasi resource lebih stabil. Studi ini relevan sebagai rujukan perbandingan AKS vs platform lain, namun tidak membandingkan AKS terhadap on-premises maupun konteks keamanan/5G.

### 2.2.5 Testbed 5G Core Cloud-Native dan Service Mesh

Atalay dkk. (2023) [6], dalam preprint arXiv "A First Look at 5G Core Deployments on Public Cloud", memberikan salah satu evaluasi kinerja pertama terhadap *deployment* 5G Core pada *public cloud* (AWS). Studi ini relevan karena secara langsung menyentuh performa 5G Core di infrastruktur cloud publik, namun berfokus murni pada kinerja jaringan — **tidak menyertakan pengukuran terhadap mekanisme keamanan Zero Trust atau mTLS**, dan tidak membandingkan terhadap *deployment* on-premises maupun AKS secara spesifik. Studi ini memperkuat gambaran bahwa evaluasi 5G Core pada *public cloud* baru mulai dilakukan komunitas riset, tapi dimensi keamanannya masih kosong.

Aldas dan Babakian (2023) [24], hasil kolaborasi Intel dan VMware yang dipublikasikan di IEEE Access, membangun *testbed* Free5GC di atas Kubernetes *cluster* tunggal dengan Istio, Envoy, dan UERANSIM, mengukur latensi komunikasi UDM-UDR. Studi ini memvalidasi kelayakan kombinasi Free5GC + Istio + Envoy + UERANSIM sebagai *testbed* yang dapat direproduksi — meski menggunakan Free5GC (bukan Open5GS seperti penelitian ini) dan tidak membandingkan platform cloud vs on-premises.

Dab et al. (2020) [25], dari Orange Labs, membangun *Cloud-Native Service Function Chaining* untuk 5G menggunakan Kubernetes (Kind) dengan *Network Service Mesh*, dibandingkan pendekatan berbasis VM. Temuan: pendekatan container jauh lebih cepat dari VM. Studi ini tidak melibatkan Istio, mTLS, atau AKS.

### 2.2.6 Studi Paling Relevan: Pengukuran Overhead Zero Trust pada 5G Core Berbasis Kubernetes

Kulkarni dan Fahmy dari Purdue University adalah kelompok riset **paling relevan** yang ditemukan dalam kajian literatur ini, dengan dua publikasi yang saling melengkapi. Pertama, makalah IEEE MILCOM 2024 "Securing the Cloud-Native 5G Control Plane" [7] memperkenalkan ZTX-SEM (*Zero Trust X Security Enforcement Microservice*), sebuah *sidecar* keamanan *protocol-agnostic* yang diuji pada *testbed* Open5GS di atas Kubernetes, dibandingkan terhadap Istio. Kedua, disertasi doktoral Kulkarni (2025) [8], Bab 4, menyajikan versi lebih lengkap dari eksperimen yang sama. Kedua publikasi mengukur waktu *UE Registration*, waktu *PDU Session Establishment*, serta utilisasi CPU/memori — **identik** dengan metrik utama penelitian ini — pada *cluster* Kubernetes tunggal (CloudLab, *bare-metal*), dengan Istio v1.22.1 sebagai *baseline* pembanding.

Temuan utamanya, yang telah diverifikasi langsung terhadap naskah lengkap kedua publikasi: ZTX-SEM menghasilkan penurunan waktu transaksi sebesar 28%, 26%, dan 32% berturut-turut untuk *UE Registration*, *PDU Session Establishment*, dan prosedur inti lain, serta penurunan utilisasi resource sebesar 75% dibanding Istio. Namun kedua publikasi **sama sekali tidak melibatkan perbandingan platform cloud** (AKS atau platform *managed* lainnya) — seluruh eksperimen dilakukan pada satu *cluster bare-metal* tunggal.

Karena kesamaan metodologis yang tinggi (Network Function Open5GS yang sama, metrik pengukuran yang sama, penggunaan Istio sebagai mekanisme mTLS pembanding yang sama), penelitian ini memosisikan kontribusinya sebagai kelanjutan dari jalur riset Kulkarni dan Fahmy, dengan menambahkan dimensi perbandingan platform (AKS vs on-premises) yang belum pernah dieksplorasi oleh kelompok riset tersebut maupun studi lain yang ditemukan (lihat Bagian 2.3).

---

## 2.3 Posisi Penelitian

Tabel 2.2 memetakan posisi setiap studi kunci terhadap tiga dimensi penelitian yang menjadi fokus proposal ini: (a) perbandingan platform cloud vs on-premises, (b) konteks 5G Core SBA, dan (c) pengukuran overhead Zero Trust/mTLS secara kuantitatif.

**Tabel 2.2 — Peta Posisi Kesenjangan Penelitian**

| Studi | Perbandingan Platform Cloud | Konteks 5G Core SBA | Overhead ZT/mTLS Terukur |
|---|:---:|:---:|:---:|
| Straesser et al. (2023) [9] | Ya (GKE vs self-hosted) | Tidak | Tidak |
| Cardas et al. (2025) [10] | Ya (EKS vs Nomad) | Tidak | Tidak |
| Khan (2024) [11] | Ya (AKS vs EKS) | Tidak | Tidak |
| Atalay dkk. (2023) [6] | Sebagian (AWS, tanpa on-prem) | Ya | Tidak |
| Aldas & Babakian (2023) [24] | Tidak (cluster tunggal) | Ya | Sebagian (mTLS inheren pada Istio, tidak diukur terpisah) |
| Kulkarni & Fahmy (2024, 2025) [7][8] | Tidak (cluster tunggal) | Ya | Ya |
| **Penelitian ini** | **Ya (AKS vs on-premises)** | **Ya** | **Ya** |

![Gambar 2.4 — Diagram Venn Tiga Dimensi Posisi Penelitian](figures/gambar-2.4-venn.png)

Gambar 2.4 menegaskan secara visual bahwa irisan ketiga dimensi (tengah diagram) kosong sebelum penelitian ini — setiap studi yang ditemukan hanya menempati satu atau dua dari tiga lingkaran, sementara irisan platform ∩ overhead ZT tanpa konteks 5G (kiri-bawah) bahkan tidak terisi satu studi pun.

Tidak ditemukan satu pun studi dalam kajian literatur ini yang memenuhi ketiga dimensi sekaligus. Studi yang paling mendekati, Kulkarni & Fahmy (2024, 2025) [7][8], memenuhi dua dari tiga dimensi (konteks 5G dan pengukuran overhead ZT), namun sama sekali tidak menyentuh dimensi perbandingan platform. Atalay dkk. (2023) [6] menyentuh konteks 5G Core pada cloud publik namun tanpa pembanding on-premises dan tanpa dimensi keamanan. Sebaliknya, tiga studi perbandingan platform (Straesser et al. [9], Cardas et al. [10], Khan [11]) tidak satu pun membahas konteks 5G maupun dimensi keamanan.

**Kombinasi elemen yang sudah banyak diteliti** mencakup: konsep Zero Trust Architecture secara umum [12][18][16], performa *service mesh* generik [17][19], dan perbandingan platform cloud tanpa dimensi keamanan [9][10][22][23][11]. **Kombinasi elemen yang masih jarang diteliti**: irisan spesifik antara perbandingan platform (AKS vs on-premises), konteks 5G Core SBA, dan pengukuran overhead ZT/mTLS — tidak ditemukan pada satu pun studi yang dikaji, termasuk pada studi yang secara individual sudah menyentuh dua dari tiga dimensi tersebut.

**Framing kontribusi penelitian**: mengacu pada kesenjangan yang dipetakan di atas, kontribusi penelitian ini paling tepat digambarkan sebagai kelanjutan dari jalur metodologi pengukuran overhead Zero Trust milik Kulkarni & Fahmy [7][8], dengan satu perbedaan mendasar: eksperimen dijalankan pada dua platform (AKS dan on-premises) alih-alih satu *cluster bare-metal* tunggal, sehingga dimensi platform yang belum tersentuh pada literatur yang dikaji dapat terisi. Framing ini — perluasan metodologis, bukan klaim topik yang sepenuhnya baru — lebih presisi dan dapat dipertanggungjawabkan secara akademis, sekaligus menegaskan bahwa desain eksperimen penelitian ini berpijak pada metodologi yang sudah tervalidasi di literatur, bukan dirancang dari nol.

---

## Ringkasan Kebutuhan Gambar (untuk memudahkan pembuatan)

| No. | Judul Gambar | Jenis | Status |
|---|---|---|---|
| 2.1 | Arsitektur 5G Core SBA (star topology NF + SBI) | Diagram arsitektur | Belum dibuat — masih rekomendasi konten (lihat placeholder di atas) |
| 2.2 | Sequence diagram Registration + PDU Session Establishment | Sequence diagram | ✅ Selesai — `figures/gambar-2.2-sequence.svg`/`.png` |
| 2.3 | Pola sidecar proxy Istio (2 Pod, app+Envoy, alur mTLS) | Diagram komponen | ✅ Selesai — `figures/gambar-2.3-sidecar.svg`/`.png` |
| 2.4 | Diagram Venn posisi penelitian (3 dimensi gap) | Diagram Venn | ✅ Selesai — `figures/gambar-2.4-venn.svg`/`.png` |

*Catatan: Gambar 2.1 belum dibuat filenya. Sumber SVG (bisa diedit langsung) untuk 2.2–2.4 tersimpan di `naskah/figures/`.*
