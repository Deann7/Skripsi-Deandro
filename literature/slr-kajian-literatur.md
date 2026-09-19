# Laporan Kajian Literatur (Systematic Literature Review)
## Trade-Off Kinerja dan Keamanan Zero Trust Berbasis Mutual TLS pada 5G Core Service-Based Architecture: Studi Komparatif Azure Kubernetes Service (AKS) dan Kubernetes On-Premises

**Disusun oleh:** Deandro (NPM 2306213174)
**Program Studi:** Teknik Komputer
**Dosen Pembimbing:** Dr. Ruki Harwahyu

---

## Ringkasan Eksekutif

Dokumen ini merangkum proses kajian literatur sistematis yang dilakukan untuk memastikan bahwa permasalahan yang diangkat dalam proposal skripsi merupakan kesenjangan penelitian (research gap) yang valid, bukan sekadar asumsi. Pencarian dilakukan secara bertahap mengikuti kerangka PRISMA, menghasilkan 16 sumber yang relevan setelah proses penyaringan. Temuan utama menunjukkan bahwa kombinasi tiga elemen dalam penelitian ini, yaitu perbandingan platform Azure Kubernetes Service dengan Kubernetes on-premises, konteks 5G Core Service-Based Architecture, dan pengukuran overhead keamanan Zero Trust berbasis mTLS, belum pernah diteliti secara bersamaan dalam literatur yang ditemukan. Ditemukan pula satu disertasi doktoral dari Purdue University (2025) yang membahas topik sangat berdekatan dan perlu dijadikan rujukan utama pada Bab 1 dan Bab 2.

---

## 1. Rumusan Masalah dan Pertanyaan Penelitian

**Pertanyaan penelitian utama:**
Bagaimana perbandingan trade-off kinerja (latensi prosedural, overhead CPU/RAM, throughput) dan keamanan Zero Trust berbasis mTLS pada 5G Core Service-Based Architecture yang dijalankan di Azure Kubernetes Service dibandingkan dengan Kubernetes on-premises pada spesifikasi yang setara?

**Sub-pertanyaan penelitian:**
1. Seberapa besar overhead performa yang ditimbulkan oleh penerapan Zero Trust/mTLS pada SBA, dan apakah perbedaan tersebut signifikan antara AKS dan on-premises?
2. Faktor apa (misalnya CNI, virtualisasi, noisy neighbor) yang mendorong perbedaan overhead antar platform?
3. Apakah trade-off keamanan terhadap performa ini bersifat signifikan secara arsitektural, atau masih berada dalam batas toleransi untuk keputusan deployment praktis?

**Penilaian kelayakan (kriteria FINER):**

| Kriteria | Penilaian |
|---|---|
| Feasible | Memerlukan langganan Azure dan laboratorium cluster 3 node; dapat dipenuhi |
| Interesting | Relevan bagi operator telekomunikasi yang mengevaluasi migrasi ke cloud |
| Novel | Lihat Bagian 4 (Analisis Kesenjangan Penelitian) |
| Ethical | Tidak melibatkan data manusia; risiko dual-use rendah |
| Relevant | Selaras dengan 3GPP TS 33.501 dan tren adopsi 5G Core berbasis cloud-native |

---

## 2. Metodologi Pencarian Literatur

Pencarian dilakukan setelah menelusuri jurnal-jurnal yang relevan di internet, termasuk arXiv, secara bertahap dalam dua sesi (12 kata kunci pencarian) yang kemudian diperluas melalui pencarian tambahan untuk melengkapi cakupan topik container orchestration benchmarking, testbed service mesh 5G, dan pengukuran overhead keamanan Zero Trust pada 5G Core.


### Kriteria Inklusi
1. Membahas Zero Trust dan/atau mTLS dalam konteks infrastruktur cloud-native (Kubernetes, service mesh) atau 5G Core/SBA.
2. Dipublikasikan pada rentang 2019 sampai 2026.
3. Berupa jurnal peer-review, prosiding konferensi, tinjauan sistematis, tesis, disertasi, atau preprint arXiv dari kelompok riset yang teridentifikasi.
4. Berbahasa Inggris.

### Kriteria Eksklusi
1. Berfokus murni pada lapisan RAN/air-interface/PHY tanpa keterkaitan dengan infrastruktur core atau cloud-native.
2. Berfokus murni pada desain primitif kriptografi (misalnya post-quantum cryptography, hardware root-of-trust) tanpa evaluasi infrastruktur container atau cloud.
3. Berupa konten blog vendor atau materi pemasaran tanpa keterbukaan metodologi.
4. Berada di luar topik inti penelitian (misalnya penjadwalan sumber daya edge-cloud generik, atau keamanan gRPC generik yang tidak spesifik terhadap 5G).

### Alur Penyaringan (mengikuti kerangka PRISMA)

```
┌─────────────────────────────────────────────────────────────┐
│  IDENTIFIKASI                                                │
│  Rekaman ditemukan dari 12 pencarian utama                   │
│  ditambah pencarian pelengkap (benchmarking container        │
│  orchestration, testbed service mesh 5G, perbandingan         │
│  platform cloud, overhead keamanan ZT pada 5G Core)          │
│                                          ~36 kandidat unik    │
│  Setelah penghapusan duplikat           29 rekaman unik       │
└───────────────────────────┬───────────────────────────────────┘
                             │
┌───────────────────────────▼───────────────────────────────────┐
│  PENYARINGAN (judul dan abstrak)                              │
│  Disaring berdasarkan kriteria eksklusi        -12 rekaman     │
│  Lolos penyaringan                              17 rekaman     │
└───────────────────────────┬───────────────────────────────────┘
                             │
┌───────────────────────────▼───────────────────────────────────┐
│  KELAYAKAN (pemeriksaan naskah lengkap)                        │
│  Berhasil diverifikasi naskah lengkap           17 rekaman      │
│  Ditolak setelah pemeriksaan (isu kredibilitas)  -1 rekaman     │
└───────────────────────────┬───────────────────────────────────┘
                             │
┌───────────────────────────▼───────────────────────────────────┐
│  DIMASUKKAN DALAM SINTESIS AKHIR              16 rekaman        │
└─────────────────────────────────────────────────────────────┘
```

---

## 3. Matriks Literatur

| No. | Penulis (Tahun) | Judul | Jenis dan Sumber | Testbed/Metode | Platform | Metrik | Temuan Utama |
|---|---|---|---|---|---|---|---|
| 1 | Gambo & Almulhem (2025) | Zero Trust Architecture: A Systematic Literature Review | SLR PRISMA, arXiv 2503.11659 | Kajian pustaka 2016–2025 | Tidak ada (taksonomi) | Tidak ada | Menyusun taksonomi domain aplikasi ZTA; tidak menyebut Kubernetes, 5G, atau AKS secara eksplisit |
| 2 | Mushtaq, Mohsin, & Mushtaq (2025) | A Systematic Literature Review on the Implementation and Challenges of Zero Trust Architecture Across Domains | SLR PRISMA, Sensors 25(19):6118 | 74 studi (2016–2025), enam basis data akademik | Tidak ada (taksonomi) | Tidak ada | Domain mobile network hanya mencakup 5 dari 74 studi; tidak satu pun membahas Kubernetes atau container orchestration |
| 3 | dos Santos (2025) | Applying Zero Trust to Kubernetes Clusters | SLR, ARIS2-Journal | 100 artikel disaring menjadi 11 | Kubernetes generik | Tidak ada data kuantitatif baru | Menyusun peta jalan integrasi tooling ZT pada Kubernetes; tidak menyinggung 5G atau AKS |
| 4 | Bremler-Barr et al. (2024) | Performance Comparison of Service Mesh Frameworks | Eksperimen, arXiv 2411.02267 | Benchmark Istio, Linkerd, Kuma, Consul | Kubernetes generik | Latensi p50/p90/p99, CPU, throughput | Istio menggunakan CPU 2 sampai 3 kali lebih besar dari mesh lain; mTLS sendiri tidak signifikan menambah latensi namun menambah beban CPU |
| 5 | Rodigari et al. (2021) | Perbandingan performa service mesh multi-cloud | Eksperimen, arXiv 2105.02334 | Benchmark service mesh | Multi-cloud (generik) | Latensi, overhead resource | Mengklaim menjadi studi multi-cloud pertama untuk performa service mesh |
| 6 | (2026) | Post-Quantum Identity-Based TLS for 5G Service-Based Architecture and Cloud-Native Infrastructure | Konseptual, arXiv 2602.04238 | Tidak ada testbed | Tidak ada | Tidak ada | Merupakan desain konseptual skema PQ-identity-TLS untuk SBA, bukan studi empiris |
| 7 | Zhang, Zhang, & Chen (2025) | Toward Zero Trust in 5G Industrial Internet Collaboration Systems | Digital Communications and Networks 11:547-555 | Analisis kesenjangan konseptual | Tidak ada | Tidak ada | Menyajikan pola analisis kesenjangan antara teknik eksisting dan ZTA penuh; scope-nya adalah 5G Industrial Internet/edge, bukan 5G Core SBA cloud-native |
| 8 | Straesser et al. (2023) | A Systematic Approach for Benchmarking of Container Orchestration Frameworks (COFFEE) | ACM/SPEC ICPE 2023 | Kubernetes vs Nomad, self-hosted bare-metal vs Google Cloud (GKE) | Self-hosted vs GKE | Readiness time, removal time, RTT jaringan | Precedent metodologi terdekat untuk desain self-hosted vs managed-cloud; tidak ada dimensi keamanan |
| 9 | Cardas et al. (2025) | A Comparative Analysis of Self-Hosted Nomad and Managed Kubernetes for Container Orchestration | IEEE ICITCE 2025 | AWS EKS vs self-hosted Nomad | EKS vs self-hosted | Latensi, throughput, CPU/memory, biaya | Nomad 20% lebih rendah latensi dan 3,6 kali lebih murah dari EKS; tidak ada dimensi keamanan |
| 10 | Cicchiello (2021) | Analysis, Modeling and Implementation of Cost Models for a Multi-Cloud Kubernetes Context | Tesis Master, Politecnico di Torino | Model biaya AWS, GCP, Azure, on-premises | Multi-cloud dan on-premises | Model biaya (USD/jam) | Berfokus pada ekonomi biaya, bukan performa atau keamanan |
| 11 | Straesser (2025) | Benchmarking and Modeling of Container Orchestration Frameworks as a Basis of Modern Cloud Applications | Disertasi PhD, Universitas Würzburg | Disertasi penuh dari studi COFFEE (No. 8) | Self-hosted, Google Cloud | Container start time, readiness/removal time | Menegaskan bahwa COFFEE merupakan bagian dari riset doktoral matang; tidak menyentuh AKS, ZT, atau 5G |
| 12 | Aldas & Babakian (2023) | Cloud-Native Service Mesh Readiness for 5G and Beyond | IEEE Access, Intel dan VMware | Free5GC di atas Kubernetes tunggal, Istio, Envoy, UERANSIM | Cluster tunggal generik | Latensi komunikasi UDM-UDR | Memvalidasi kelayakan testbed Free5GC + Istio + Envoy + UERANSIM sebagai kombinasi yang dapat direproduksi; tidak membandingkan AKS dengan on-premises |
| 13 | Khan (2024) | Comparison of Public Cloud Platforms using Automated CI/CD Pipelines | Tesis Master, KTH/Aalto | AWS EKS vs Azure AKS melalui GitLab CI/CD | AKS vs EKS | Kecepatan deployment, CPU/memory, biaya | Azure 44% lebih cepat deploy namun EKS memiliki utilisasi resource yang lebih stabil; tidak ada dimensi keamanan, dan bukan perbandingan AKS terhadap on-premises |
| 14 | Dab et al. (2020) | Cloud-Native Service Function Chaining for 5G Based on Network Service Mesh | IEEE ICC 2020, Orange Labs | Kubernetes (Kind) dengan Network Service Mesh vs VM-based SFC | Kubernetes generik | Waktu deployment, latensi end-to-end | Container jauh lebih cepat dari pendekatan berbasis VM; tidak melibatkan Istio, mTLS, atau AKS |
| 15 | **Kulkarni (2025)** | Operator-Centric Strategies for Enhancing Performance and Reliability of Cloud-Native 5G Core and Wi-Fi Access Networks (Bab 4: ZTX-SEM) | **Disertasi PhD, Purdue University**, pembimbing Sonia Fahmy | Open5GS di atas Kubernetes (CloudLab, cluster tunggal), pembanding Istio v1.22.1 | Cluster tunggal bare-metal (bukan AKS) | UE Registration time, PDU Session Establishment time, CPU/memory utilization | Studi paling relevan yang ditemukan. Sistem keamanan Zero Trust custom (ZTX-SEM) menghasilkan latensi 28-32% lebih rendah dan CPU 75% lebih rendah dibanding Istio. Tidak melibatkan perbandingan platform cloud sama sekali |
| 16 | Panda (2025) | Securing 5G Critical Interfaces: A Zero Trust Approach for Next-Generation Network Resilience | IEEE ICIT 2025 | Analisis konseptual (threat modeling STRIDE) | Tidak ada | Tidak ada | Menyatakan secara eksplisit bahwa belum ada penelitian yang secara spesifik membahas implementasi Zero Trust pada antarmuka kritis 5G, memperkuat klaim kesenjangan penelitian |

---

## 4. Analisis Kesenjangan Penelitian

### 4.1 Temuan Penting

Kajian literatur ini menemukan satu sumber yang sangat relevan dan perlu mendapat perhatian khusus, yaitu disertasi doktoral Kulkarni (2025) dari Purdue University (nomor 15 pada matriks di atas). Bab 4 disertasi tersebut mengembangkan sistem keamanan Zero Trust bernama ZTX-SEM dan mengujinya pada infrastruktur Open5GS di atas Kubernetes, menggunakan metrik yang serupa dengan yang direncanakan dalam proposal ini, yaitu waktu registrasi UE, waktu pembentukan sesi PDU, serta utilisasi CPU dan memori.

Temuan ini menunjukkan bahwa pengukuran overhead keamanan Zero Trust pada 5G Core berbasis Kubernetes bukan lagi wilayah yang sepenuhnya belum dijamah. Meskipun demikian, disertasi tersebut menggunakan satu cluster Kubernetes tunggal (CloudLab, bare-metal) dan sama sekali tidak melakukan perbandingan antar platform cloud. Dengan demikian, kesenjangan penelitian yang tersisa menjadi lebih spesifik dan lebih sempit dibandingkan asumsi awal, namun tetap valid.

### 4.2 Peta Posisi Kesenjangan Penelitian

Tabel berikut mengilustrasikan posisi setiap studi kunci terhadap tiga dimensi penelitian yang menjadi fokus proposal ini.

| Studi | Perbandingan Platform Cloud | Konteks 5G Core SBA | Overhead ZT/mTLS Terukur |
|---|:---:|:---:|:---:|
| Straesser et al. (2023) | Ya (GKE vs self-hosted) | Tidak | Tidak |
| Cardas et al. (2025) | Ya (EKS vs Nomad) | Tidak | Tidak |
| Khan (2024) | Ya (AKS vs EKS) | Tidak | Tidak |
| Aldas & Babakian (2023) | Tidak (cluster tunggal) | Ya | Sebagian (mTLS inheren pada Istio, tidak diukur terpisah) |
| Kulkarni (2025) | Tidak (cluster tunggal) | Ya | Ya |
| **Penelitian yang diusulkan** | **Ya (AKS vs on-premises)** | **Ya** | **Ya** |

Tabel ini menunjukkan bahwa tidak ada satu pun studi yang ditemukan memenuhi ketiga dimensi sekaligus. Studi yang paling mendekati (Kulkarni, 2025) memenuhi dua dari tiga dimensi, sementara tiga studi lain memenuhi dimensi perbandingan platform namun tanpa konteks 5G Core maupun keamanan.

### 4.3 Jawaban terhadap Sub-Pertanyaan Kesenjangan

**Apakah terdapat studi yang identik dengan penelitian ini?**
Tidak ditemukan. Studi terdekat (Kulkarni, 2025) memvalidasi metodologi pengukuran overhead Zero Trust pada 5G Core berbasis Kubernetes, tetapi dilakukan pada satu platform tunggal tanpa dimensi perbandingan cloud versus on-premises.

**Kombinasi elemen apa yang sudah banyak diteliti, dan apa yang masih jarang diteliti?**
Konsep Zero Trust Architecture secara umum, performa service mesh generik, serta perbandingan platform cloud tanpa dimensi keamanan tergolong sudah banyak diteliti. Sebaliknya, irisan spesifik antara perbandingan platform (AKS versus on-premises), konteks 5G Core SBA, dan pengukuran overhead ZT/mTLS belum ditemukan pada satu pun studi.

**Apakah pemilihan AKS sebagai lokasi eksperimen merupakan diferensiator akademik yang kuat?**
Ya, dengan catatan penting. Desain eksperimen berbasis perbandingan platform cloud bukan hal baru, karena telah dilakukan pada konteks lain (GKE, EKS, Nomad). Kekuatan novelty penelitian ini terletak pada kombinasi spesifik, yaitu menerapkan pendekatan pengukuran overhead ZT/mTLS yang telah divalidasi oleh Kulkarni (2025) ke dalam desain eksperimen perbandingan platform AKS versus on-premises, sebuah kombinasi yang belum pernah dilakukan.

**Apakah metrik yang direncanakan sudah sesuai standar?**
Ya. Metrik latensi prosedural, overhead CPU/RAM, dan throughput yang direncanakan konsisten dengan metrik yang digunakan pada disertasi Kulkarni (2025) serta studi Bremler-Barr et al. (2024), Straesser et al. (2023), dan Khan (2024). Kesesuaian ini memperkuat validitas rancangan metodologis penelitian.

### 4.4 Rekomendasi Framing Kontribusi

Berdasarkan temuan di atas, kontribusi penelitian ini sebaiknya diposisikan sebagai perluasan (extension) dari metodologi pengukuran overhead Zero Trust yang telah divalidasi oleh Kulkarni (2025), dengan menambahkan dimensi perbandingan platform (AKS versus on-premises) yang belum pernah diteliti. Framing ini lebih presisi dan lebih dapat dipertanggungjawabkan dibandingkan mengklaim pengukuran overhead Zero Trust pada 5G Core sebagai sesuatu yang sepenuhnya baru.

---

## 5. Kesimpulan

Kajian literatur ini menunjukkan bahwa permasalahan yang diangkat dalam proposal skripsi merupakan kesenjangan penelitian yang valid dan didukung oleh bukti pencarian yang memadai, bukan sekadar asumsi. Kesenjangan tersebut bersifat spesifik pada irisan tiga dimensi, yaitu perbandingan platform AKS dengan on-premises, konteks 5G Core Service-Based Architecture, dan pengukuran overhead keamanan Zero Trust berbasis mTLS. Disertasi Kulkarni (2025) dari Purdue University wajib dicantumkan sebagai rujukan utama pada Bab 1 dan Bab 2 karena merupakan studi paling relevan yang ditemukan, sekaligus menjadi dasar argumentasi bahwa penelitian ini merupakan perluasan yang logis dari metodologi yang sudah teruji, bukan pengulangan.


