# BAB 4 EKSPERIMEN DAN ANALISIS

*Draft — mengikuti sistematika UI. Seluruh angka pada bab ini bersumber langsung dari `results/*.csv`/`*.json` dan dapat direproduksi menggunakan skrip pada `scripts/` sesuai prosedur Bab 3. Status: draft awal, perlu direview pembimbing.*

Bab ini memaparkan hasil pengukuran pada ketiga tahap eksperimen (Bab 3.4), diikuti perbandingan lintas platform yang menjadi kontribusi utama penelitian ini, dan ditutup dengan pembahasan yang menjawab langsung rumusan masalah dan hipotesis pada Bab 1.

---

## 4.1 Hasil Tahap 1 vs Tahap 2 (On-Premises)

### 4.1.1 Latensi Prosedural

**Tabel 4.1 — Latensi Prosedural On-Premises: Tanpa ZT vs mTLS (n=60 per kondisi)**

| Metrik | Tahap 1 (tanpa ZT) mean | Tahap 2 (mTLS) mean | Overhead mean | p50 T1 | p50 T2 | p95 T1 | p95 T2 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Registration (ms) | 23,60 | 72,02 | **+205,2%** | 25,00 | 75,00 | 29,00 | 106,00 |
| PDU Session Establishment (ms) | 15,57 | 43,07 | **+176,7%** | 15,00 | 41,00 | 17,00 | 53,00 |
| Total attach (ms) | 39,17 | 115,08 | **+193,8%** | 40,00 | 117,00 | 47,00 | 156,00 |

Uji Mann-Whitney U pada ketiga metrik menghasilkan U=0 (separasi sempurna — setiap sampel Tahap 2 lebih besar dari setiap sampel Tahap 1), p≈3×10⁻²¹, dan korelasi *rank-biserial* r=1,000 (effect size maksimum) — perbedaan bukan kebetulan/*noise* pengukuran (`reports/tahap2-mtls.md` Bagian 5).

### 4.1.2 Utilisasi CPU dan RAM

**Tabel 4.2 — Resource Usage On-Premises, 10 NF SBI (AMF, AUSF, BSF, NRF, NSSF, PCF, SCP, SMF, UDM, UDR)**

| Kondisi | CPU total (millicore) | RAM total (MiB) |
|---|---:|---:|
| Tanpa Zero Trust | 12,54 | 96,83 |
| Dengan mTLS (app + sidecar) | 48,08 | 495,62 |
| **Overhead** | **+283,6%** | **+411,8%** |

Dari total kondisi mTLS, kontribusi *sidecar* Envoy sendiri (38,25 millicore CPU; 353,59 MiB RAM) jauh melebihi kontribusi proses NF Open5GS yang diamankannya (9,83 millicore CPU; 142,03 MiB RAM) — rasio sidecar/app 3,67× CPU dan 3,32× RAM.

### 4.1.3 Throughput Data-Plane

**Tabel 4.3 — Throughput On-Premises via iperf3 (uesimtun0 → UPF → iperf3-server)**

| Kondisi | n | mean received (Mbps) |
|---|---:|---:|
| Tanpa Zero Trust | 9 | 307,04 |
| Dengan mTLS | 10 | 306,80 |
| **Selisih** | | **-0,08%** |

---

## 4.2 Hasil Tahap 3 (Azure Kubernetes Service)

### 4.2.1 Latensi Prosedural

**Tabel 4.4 — Latensi Prosedural AKS: Tanpa ZT vs mTLS PERMISSIVE (n=20 per kondisi)**

| Metrik | AKS no-ZT mean | AKS mTLS mean | Overhead mean | p50 no-ZT | p50 mTLS | p95 no-ZT | p95 mTLS |
|---|---:|---:|---:|---:|---:|---:|---:|
| Registration (ms) | 24,30 | 64,30 | **+164,6%** | 25,00 | 64,00 | 32,00 | 81,00 |
| PDU Session Establishment (ms) | 17,55 | 59,35 | **+238,2%** | 17,00 | 40,00 | 23,00 | 222,00 |
| Total attach (ms) | 41,90 | 123,65 | **+195,1%** | 42,00 | 114,00 | 53,00 | 262,00 |

Uji Mann-Whitney U menghasilkan pola identik dengan Tahap 2: U=0 pada ketiga metrik (separasi sempurna), p≈6,3×10⁻⁸, korelasi *rank-biserial* r=1,000. Perlu dicatat p95 PDU Session Establishment melonjak tajam pada kondisi mTLS (222,00 ms, dibanding p50 hanya 40,00 ms) — mengindikasikan adanya *tail latency* yang jauh lebih besar dari kondisi tipikal, konsisten dengan salah satu arah hipotesis penelitian (Bab 1.3, poin 3) mengenai disparitas latensi rata-rata vs latensi ekor; dibahas lebih lanjut pada Sub-bab 4.5.

### 4.2.2 Utilisasi CPU dan RAM

**Tabel 4.5 — Resource Usage AKS, 10 NF SBI (skala sama dengan Tabel 4.2)**

| Kondisi | CPU total (millicore) | RAM total (MiB) |
|---|---:|---:|
| Tanpa Zero Trust | 11,58 | 98,62 |
| Dengan mTLS (app + sidecar) | 41,91 | 447,57 |
| **Overhead** | **+261,8%** | **+353,9%** |

Sidecar Envoy pada kondisi mTLS berkontribusi 33,40 millicore CPU dan 307,16 MiB RAM dari total — pola yang sama (sidecar mendominasi overhead) seperti Tahap 2.

### 4.2.3 Throughput Data-Plane

**Tabel 4.6 — Throughput AKS via iperf3 (n=10 per kondisi)**

| Kondisi | mean received (Mbps) |
|---|---:|
| Tanpa Zero Trust | 615,03 |
| Dengan mTLS | 608,74 |
| **Selisih** | **-1,0%** |

Nilai absolut throughput AKS (±610 Mbps) jauh lebih tinggi dari on-premises (±307 Mbps, Tabel 4.3) — perbedaan yang dipengaruhi karakteristik jaringan virtual Azure CNI Overlay dan bukan fokus perbandingan penelitian ini (lihat Sub-bab 3.6 mengenai pemilihan overhead relatif sebagai unit analisis utama). Yang relevan terhadap pertanyaan penelitian adalah **arah dan besar perubahan relatif** akibat mTLS, yang pada kedua platform sama-sama mendekati nol.

### 4.2.4 Mode STRICT: Verifikasi Keterbatasan Lintas Platform

Sesuai rencana pengujian tambahan pada `reports/tahap3-aks-plan.md` Bagian 5, `PeerAuthentication` mode STRICT diuji ulang secara eksplisit pada AKS untuk memverifikasi apakah keterbatasan yang ditemukan pada Tahap 2 (Bab 3.2.3) bersifat spesifik-platform atau struktural pada arsitektur Open5GS. Hasilnya: **STRICT gagal identik** pada AKS — permintaan autentikasi UE (`POST /nausf-auth/v1/ue-authentications`) dari SCP ke AUSF ditolak dengan `503 upstream_reset_before_response_started{connection_termination}`, dengan bukti log Envoy yang sama persis (tujuan berupa pod IP langsung, diklasifikasikan `PassthroughCluster`, bukan *cluster* mesh bernama). Registrasi UE gagal total selama STRICT aktif, dan pulih seketika saat diturunkan kembali ke PERMISSIVE.

Temuan ini mengonfirmasi bahwa akar masalah adalah **arsitektur Open5GS itu sendiri** (registrasi NF ke NRF menggunakan pod IP, bukan nama Service Kubernetes) — bukan konfigurasi Istio yang keliru pada satu platform tertentu, dan bukan pula karakteristik jaringan spesifik-cloud. Ini menjawab secara langsung bagian dari sub-pertanyaan penelitian ke-2 (Bab 1.2): setidaknya untuk keterbatasan spesifik ini, perbedaan platform **tidak** menjadi faktor penentu.

---

## 4.3 Perbandingan Lintas Platform (On-Premises vs AKS)

Perbandingan pada sub-bab ini menjadi kontribusi utama penelitian — irisan yang belum ditemukan pada literatur yang dikaji (Bab 2.3).

### 4.3.1 Baseline Murni (Tanpa Zero Trust)

**Tabel 4.7 — Perbandingan Baseline Lintas Platform (Total Attach Latency)**

| Platform | Mean (ms) | Selisih terhadap on-premises |
|---|---:|---:|
| On-premises (Tahap 1) | 39,17 | — |
| AKS (Tahap 3, no-ZT) | 41,90 | **+7,0%** |

Meski spesifikasi *node* AKS lebih kecil dari host on-premises (Bab 3.3.2, keterbatasan kuota *subscription*), latensi *cold-attach* baseline kedua platform berbeda tipis (+7,0%) — jauh lebih kecil dibanding kekhawatiran awal bahwa virtualisasi jaringan cloud akan mendominasi hasil pengukuran. Ini memberi keyakinan bahwa perbandingan overhead relatif pada Sub-bab 4.3.2 di bawah bertumpu pada kondisi baseline yang sebanding (*comparable*), bukan dua platform dengan karakteristik dasar yang jauh berbeda.

### 4.3.2 Overhead Relatif mTLS: Temuan Utama

**Tabel 4.8 — Overhead mTLS Lintas Platform (Ringkasan Seluruh Metrik)**

| Metrik | Overhead On-Premises | Overhead AKS | Selisih Overhead |
|---|---:|---:|---:|
| Total attach latency (mean) | +193,8% | +195,1% | **+1,3 poin persentase** |
| Registration latency (mean) | +205,2% | +164,6% | -40,6 poin persentase |
| PDU Session latency (mean) | +176,7% | +238,2% | +61,5 poin persentase |
| CPU (10 NF SBI) | +283,6% | +261,8% | -21,8 poin persentase |
| RAM (10 NF SBI) | +411,8% | +353,9% | -57,9 poin persentase |
| Throughput data-plane | -0,08% | -1,0% | -0,92 poin persentase |

**Temuan kunci**: overhead **total attach latency** — metrik utama yang menjadi fokus penelitian (Bab 1.4, tujuan 1) — hampir identik lintas platform (+193,8% vs +195,1%, selisih hanya 1,3 poin persentase), meski diukur pada dua infrastruktur yang secara fundamental berbeda (bare-metal terkontrol penuh vs *managed cloud* dengan CNI virtual). Konsistensi ini **tidak berlaku secara merata pada seluruh metrik**: Registration dan PDU Session secara individual menunjukkan selisih overhead yang lebih besar (40,6 dan 61,5 poin persentase) meski keduanya bergerak searah (sama-sama meningkat tajam) — mengindikasikan bahwa *komposisi* penyebab overhead pada tiap prosedur bisa sedikit berbeda antar platform (mis. distribusi jumlah *hop* SBI berbeda antara jalur autentikasi dan jalur pembentukan sesi), meski *total* akhir kebetulan saling meniadakan menjadi hampir sama. Overhead *resource* (CPU/RAM) konsisten *arahnya* (sama-sama sangat besar, 250–400%) namun tidak sedekat metrik latensi total. Overhead throughput sama-sama dapat diabaikan pada kedua platform.

### 4.3.3 Sintesis: Menjawab Sub-Pertanyaan Penelitian ke-2

Sub-pertanyaan penelitian ke-2 (Bab 1.2) mempertanyakan apakah besar overhead Zero Trust/mTLS berbeda antara AKS dan on-premises, serta faktor apa yang mendorong perbedaan tersebut. Berdasarkan Tabel 4.8, jawabannya **bernuansa** (*mixed*), bukan biner:

- Pada level **agregat tertinggi** (total attach latency, metrik utama penelitian), overhead **konsisten** lintas platform — mendukung kesimpulan bahwa overhead mTLS pada 5G Core SBA bersifat *inheren pada arsitektur service mesh itu sendiri* (jumlah *hop* proxy tambahan dan *handshake* kriptografi per pemanggilan SBI), bukan artefak satu platform *deployment* tertentu.
- Pada level **metrik individual** (Registration vs PDU Session terpisah) dan **resource usage**, terdapat variasi besar overhead yang riil (puluhan poin persentase) — mengindikasikan karakteristik infrastruktur platform (CNI, penjadwalan *sidecar*, karakteristik *jitter* jaringan virtual Azure vs bare-metal) tetap memengaruhi *bagaimana* overhead terdistribusi antar tahap prosedur, meski tidak sampai mengubah kesimpulan pada level agregat.
- Kendala spesifik-platform yang ditemukan pada Bab 3.4.3 (CIS Benchmark memblokir SCTP, kebutuhan pengecualian *mesh* penuh untuk UPF, *Path MTU black-hole* akibat ICMP diblokir Azure) adalah **faktor infrastruktur konkret** yang mendorong perbedaan operasional antar platform — meski tidak secara langsung tercermin pada angka overhead performa (karena seluruhnya berhasil diatasi sebelum pengukuran akhir dijalankan), temuan ini menjawab bagian "faktor apa" dari sub-pertanyaan penelitian ke-2 secara kualitatif: *arsitektur jaringan cloud dan kebijakan keamanan bawaan platform managed* (bukan mekanisme kriptografi mTLS itu sendiri) adalah sumber tantangan implementasi yang berbeda antar platform.

---

## 4.4 Temuan Tambahan

### 4.4.1 Cakupan mTLS Tidak Penuh: Implikasi terhadap Klaim Keamanan

Sebagaimana didokumentasikan pada Bab 3.2.3 dan 3.7, mode PERMISSIVE dan keterbatasan *service discovery* berbasis pod IP menyebabkan jalur komunikasi kritis — termasuk **autentikasi UE** (AMF→SCP→AUSF) — pada kenyataannya berjalan sebagai *plaintext* melalui `PassthroughCluster`, bukan benar-benar terenkripsi mTLS, pada **kedua platform** (dikonfirmasi identik pada Sub-bab 4.2.4). Implikasinya signifikan untuk interpretasi seluruh angka overhead pada bab ini: overhead ~194–195% yang terukur adalah overhead **sistem service mesh secara keseluruhan** (termasuk *hop* proxy tambahan untuk trafik yang akhirnya tetap *plaintext*), bukan overhead kriptografi mTLS murni dalam arti sempit. Klaim keamanan "Zero Trust dengan mTLS" pada arsitektur Open5GS, tanpa modifikasi tambahan pada mekanisme *service discovery*-nya, **tidak sepenuhnya tercapai** — sebuah temuan substantif yang relevan bagi operator maupun komunitas Open5GS (Bab 1.5).

### 4.4.2 Kerapuhan Service Discovery Berbasis Pod IP (Lintas Platform)

Selama seluruh proses pengukuran (Tahap 2 dan Tahap 3), ditemukan pola kerapuhan berulang yang bersumber dari akar masalah yang sama: NF Open5GS saling meng-*cache* alamat pod IP NF lain dari hasil *discovery* NRF, dan *cache* ini tidak selalu diperbarui secara andal ketika NF yang direferensikan *restart* dan mendapat IP baru (umum terjadi pada operasi Kubernetes sehari-hari, bukan skenario tepi kasus). Gejalanya bervariasi — mulai dari `HTTP response error [400]`/`[403]`, `PAYLOAD_NOT_FORWARDED`, hingga `upstream_reset_before_response_started` — namun akar masalahnya konsisten: **arsitektur *service discovery* Open5GS dirancang mengasumsikan alamat NF relatif statis**, asumsi yang kurang sesuai dengan sifat *ephemeral* alamat pod pada Kubernetes, apalagi ketika *rolling restart* massal terjadi (mis. saat mengaktifkan *sidecar injection*). Temuan ini konsisten pada kedua platform, memperkuat kesimpulan bahwa ini adalah keterbatasan arsitektural Open5GS, bukan isu spesifik salah satu platform.

### 4.4.3 Kendala Spesifik Platform Cloud (Managed Kubernetes)

Ketiga kendala pada Tabel 3.5 (Bab 3.4.3) — pemblokiran modul kernel SCTP oleh CIS Benchmark, kebutuhan pengecualian *mesh* Istio secara penuh untuk UPF (bukan sekadar per-*port*), dan *Path MTU black-hole* akibat kombinasi *mismatch* MTU dengan pemblokiran ICMP oleh Azure NSG — **tidak satu pun** muncul pada Tahap 1/2 (bare-metal). Ketiganya bersumber dari kebijakan keamanan dan jaringan bawaan platform *managed cloud* yang tidak dapat dikonfigurasi ulang penuh oleh pengguna (berbeda dari *bare-metal* yang sepenuhnya dikontrol operator) — sebuah bentuk *trade-off* operasional tersembunyi dari migrasi ke *managed cloud* yang tidak tercermin pada angka performa akhir (karena berhasil diatasi), namun relevan bagi operator yang mempertimbangkan biaya *engineering effort* migrasi (Bab 1.5, poin 1).

---

## 4.5 Pembahasan: Menjawab Hipotesis Penelitian

Bab 1.3 mengajukan tiga arah temuan yang mungkin muncul, tanpa dapat dipastikan sebelum eksperimen dijalankan. Berdasarkan hasil Sub-bab 4.1–4.4, ketiganya dapat dievaluasi sebagai berikut:

1. **Salah atribusi sumber overhead** — **didukung sebagian**. Sub-bab 4.4.1 menunjukkan bahwa sebagian overhead yang terukur berasal dari *hop* proxy Envoy pada trafik yang bahkan tidak benar-benar terenkripsi (jalur `PassthroughCluster`), bukan murni dari komputasi kriptografi mTLS. Namun demikian, penelitian ini tidak mengisolasi lebih lanjut proporsi overhead yang berasal dari *proxying* semata vs kriptografi murni vs virtualisasi jaringan cloud — pemisahan ketiga komponen ini menjadi arah kerja lanjutan yang dicatat pada Bab 5.
2. **Titik *crossover*, bukan penurunan kinerja yang konsisten** — **tidak didukung** pada skala beban yang diuji (2 UE, pengukuran *cold-attach* tunggal per iterasi). AKS tidak menunjukkan kinerja lebih baik dari on-premises pada kondisi baseline (justru sedikit lebih lambat, +7,0%, Sub-bab 4.3.1), dan overhead mTLS-nya konsisten meningkat pada kedua platform tanpa indikasi titik balik. Pengujian pada beban lebih tinggi (Tahap 4, Bab 5) diperlukan untuk menyimpulkan arah ini secara lebih meyakinkan.
3. **Disparitas latensi rata-rata vs latensi ekor (*tail latency*)** — **didukung**, khususnya pada AKS. Sub-bab 4.2.1 menunjukkan p95 PDU Session Establishment pada AKS melonjak ke 222,00 ms (dibanding p50 hanya 40,00 ms) — disparitas yang jauh lebih ekstrem dibanding pola serupa pada on-premises (Tabel 4.1, p95 PDU Session 53,00 ms vs p50 41,00 ms). Ini adalah indikasi kuat bahwa **variabilitas** (bukan hanya rata-rata) latensi pada platform *managed cloud* berpotensi lebih besar — relevan langsung bagi kepatuhan SLA dan kelayakan *slice* URLLC yang mensyaratkan konsistensi latensi, bukan semata nilai rata-rata (Bab 1.3, poin 3).

Secara keseluruhan, hasil penelitian ini mendukung kesimpulan bahwa overhead performa Zero Trust/mTLS pada 5G Core SBA **secara agregat konsisten lintas platform** (Sub-bab 4.3.2), namun **manifestasinya pada level detail** (distribusi antar prosedur, *tail latency*, kendala implementasi) **dipengaruhi karakteristik platform *deployment***. Kedua kesimpulan ini bersifat saling melengkapi, bukan kontradiktif, dan bersama-sama memberikan jawaban yang lebih presisi dan bernuansa terhadap pertanyaan penelitian utama (Bab 1.2) dibanding sekadar "AKS lebih lambat/cepat dari on-premises".
