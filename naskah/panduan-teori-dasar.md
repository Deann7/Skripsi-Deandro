# Panduan Teori Dasar Skripsi — Dari Gambaran Besar sampai Detail

*Dokumen ini bukan bagian resmi skripsi (bukan BAB) — ini panduan belajar buat kamu sendiri, ditulis pakai bahasa sesederhana mungkin, supaya kamu paham penuh apa yang sedang kamu teliti dan kenapa.*

---

## 0. Gambaran Besar — Skripsi Ini Sebenarnya Tentang Apa?

Bayangkan begini: jaringan 5G itu bukan satu mesin besar, tapi kumpulan program-program kecil (sebut saja "petugas") yang saling telepon-teleponan untuk menyelesaikan satu tugas — misalnya "menyambungkan HP kamu ke internet". Selama ini, para petugas ini saling percaya begitu saja tanpa banyak tanya, karena mereka semua ada di "gedung" yang sama (jaringan internal operator) dan dianggap aman.

Tapi sekarang muncul pemikiran baru: **"jangan percaya siapa pun secara default, walaupun sama-sama di gedung yang sama, tetap verifikasi dulu"** — ini namanya **Zero Trust**. Cara paling umum menerapkannya adalah bikin setiap petugas wajib menunjukkan "KTP digital" dan bicara pakai kode rahasia setiap kali menelepon petugas lain — ini yang disebut **mTLS (mutual TLS)**.

Masalahnya: verifikasi KTP dan ngobrol pakai kode rahasia itu **makan waktu**. Kalau HP kamu butuh nyambung ke jaringan secepat mungkin, tapi di belakang layar para petugas jadi lebih lama ngobrol karena harus verifikasi dulu, itu bisa kerasa lambat.

**Skripsi ini mengukur: seberapa lambat sih sebenarnya? Dan apakah kelambatan itu beda kalau "gedung"-nya itu milik sendiri (on-premises) vs "gedung" sewaan di cloud (Azure/AKS)?**

Itu inti dari semuanya. Sisanya di bawah ini adalah detail teknis yang menjelaskan istilah-istilah di atas satu per satu.

---

## 1. Apa itu 5G Core dan Kenapa Strukturnya "Service-Based"?

**5G Core** adalah "otak" di belakang jaringan 5G — bagian yang mengurus hal-hal seperti: siapa kamu (autentikasi), boleh nggak kamu pakai internet (otorisasi), rute data kamu lewat mana, dst. Ini beda dari **RAN (Radio Access Network)** yang mengurus sinyal radio antara HP dan menara BTS.

Generasi jaringan sebelumnya (3G, 4G) punya arsitektur "kaku" — setiap komponen hanya bisa bicara ke komponen tertentu lewat kabel/protokol khusus, seperti telepon rumah jaman dulu yang cuma bisa nyambung ke nomor tertentu. **5G Core memperkenalkan Service-Based Architecture (SBA)**: semua komponen (disebut **Network Function/NF**) bicara satu sama lain lewat HTTP/2 — protokol yang sama seperti yang dipakai API web modern. Ini artinya NF-NF ini bisa dijalankan sebagai *microservices* biasa di atas Kubernetes, persis seperti aplikasi web modern.

**Kenapa ini penting buat skripsi kamu**: karena SBA berbasis HTTP, dia otomatis "kompatibel" dengan tools keamanan web modern seperti Istio (yang memang didesain buat microservices berbasis HTTP). Kalau 5G Core masih pakai arsitektur kaku generasi lama, penelitian macam ini nggak akan mungkin dilakukan — nggak ada "HTTP traffic" yang bisa di-mTLS-kan oleh service mesh.

---

## 2. Kenalan dengan Network Function-Network Function

Ini daftar "petugas" yang kamu deploy di eksperimen kamu, dijelaskan simpel:

| NF | Tugasnya (versi simpel) |
|---|---|
| **AMF** (Access and Mobility Management Function) | "Resepsionis" — yang pertama kali terima permintaan HP kamu mau connect, ngurus siapa kamu dan di mana posisi kamu |
| **AUSF** (Authentication Server Function) | "Satpam verifikasi ID" — mastiin kamu benar-benar pelanggan yang sah, bukan orang lain pakai SIM card palsu |
| **UDM** (Unified Data Management) | "Petugas arsip data pelanggan" — nyimpen info soal kamu sebagai pelanggan (paket data, dll) |
| **UDR** (Unified Data Repository) | "Gudang data mentah" tempat UDM dan lainnya nyimpen/ambil data |
| **NRF** (NF Repository Function) | "Buku telepon" — semua NF daftar diri ke sini, dan NF lain nanya ke NRF "AUSF ada di alamat mana?" |
| **NSSF** (Network Slice Selection Function) | "Petugas penentu jalur" — nentuin kamu masuk "jalur" (slice) jaringan yang mana (misalnya jalur khusus IoT vs jalur HP biasa) |
| **PCF** (Policy Control Function) | "Petugas aturan main" — nentuin kebijakan (misalnya kecepatan maksimal internet kamu) |
| **SMF** (Session Management Function) | "Petugas pengatur sesi internet" — ngurus proses nyalain "jalur data" kamu ke internet |
| **UPF** (User Plane Function) | "Jalur tol data sesungguhnya" — di sinilah data internet kamu (video, chat, dll) benar-benar lewat. **Beda dari NF lain**: NF lain cuma ngurus "administrasi", UPF yang benar-benar mengalirkan data |
| **BSF** (Binding Support Function) | "Petugas pencatat siapa-pegang-siapa" — bantu NF lain nemuin PCF yang tepat buat sesi tertentu |
| **SCP** (Service Communication Proxy) | "Resepsionis internal" — bukan NF fungsional, tapi *proxy* yang meneruskan panggilan antar-NF supaya NF nggak perlu tau alamat persis NF lain |

**Kenapa ini relevan buat skripsi kamu**: semua NF di atas (kecuali UPF) itu yang kamu "pasangkan" Istio — karena mereka semua ngobrol pakai HTTP/2 (SBI). UPF sengaja **tidak** dipasangkan Istio karena dia ngobrol pakai protokol beda (GTP-U, buat ngalirin data internet, bukan buat "administrasi").

---

## 3. Apa yang Terjadi Saat HP Kamu Connect ke Jaringan? (Ini yang Kamu Ukur!)

Dua proses ini yang jadi metrik utama skripsi kamu:

### a) Registration (Registrasi)
Ibarat kamu check-in di hotel. HP kamu (via gNB/menara) bilang ke AMF "halo, saya mau connect". AMF terus nanya ke AUSF "ini orang beneran pelanggan sah, nggak?" (AUSF cek ke UDM/UDR). Kalau valid, AMF kasih kamu semacam "kartu tamu sementara" dan status kamu jadi "terdaftar". Prosesnya melibatkan banyak "telepon" bolak-balik antar-NF di atas — makanya ini yang paling kerasa dampaknya kalau ditambah mTLS (karena makin banyak "telepon", makin banyak juga verifikasi KTP yang harus dilakukan).

### b) PDU Session Establishment (Pembuatan Sesi Data)
Setelah "check-in" berhasil, HP kamu minta "saya mau buka jalur internet dong". AMF terusin permintaan itu ke SMF, SMF ngatur UPF buat siapin "jalur tol" buat data kamu, dan hasilnya kamu dapat alamat IP dan bisa mulai browsing.

**Kenapa 2 hal ini yang diukur (bukan yang lain)**: karena keduanya adalah proses yang paling sering terjadi (tiap kali HP nyambung ulang ke jaringan) dan paling sensitif terhadap latency — kalau ini lambat, pengalaman pengguna langsung kerasa. Ini juga metrik yang dipakai Kulkarni (2025), studi rujukan utama kamu, jadi makai metrik yang sama membuat hasil kamu bisa dibandingkan.

---

## 4. Kenapa Keamanan Jadi Masalah di Arsitektur Kayak Gini?

Di arsitektur lama (kaku), NF-NF cuma bisa ngobrol lewat jalur khusus yang susah "disadap" orang luar. Di SBA, karena semua NF ngobrol pakai HTTP biasa di dalam jaringan Kubernetes, secara teori kalau ada satu *pod* yang berhasil disusupi (misalnya lewat *bug* di salah satu NF), penyerang bisa "menguping" atau bahkan menyamar jadi NF lain, karena secara default **tidak ada verifikasi identitas antar-NF** — semua dianggap "namanya juga di dalam cluster sendiri, pasti aman".

Inilah yang mau diatasi Zero Trust: anggap saja jaringan internal itu **tidak otomatis aman**, jadi tetap wajib verifikasi identitas + enkripsi di setiap komunikasi, walau sama-sama "orang dalam".

---

## 5. Apa itu Zero Trust (Secara Prinsip)?

Motto-nya: **"never trust, always verify"** — jangan pernah percaya begitu saja, selalu verifikasi. Ini beda dari model keamanan lama yang disebut "*perimeter security*" (keamanan pagar) — dulu orang mikir "yang penting pagar luar kuat (firewall), di dalam bebas". Zero Trust bilang: "pagar luar doang nggak cukup, karena kalau ada yang berhasil nembus atau nyamar jadi orang dalam, semua bisa diakses bebas — makanya tiap pintu di dalam juga harus dikunci dan tiap orang yang lewat harus nunjukin ID".

Zero Trust itu **konsep/filosofi**, bukan satu produk atau teknologi tunggal. Cara nerapinnya bisa macam-macam — salah satunya (yang kamu pakai) adalah **mTLS** via *service mesh*.

---

## 6. Apa itu mTLS (Mutual TLS)?

Kamu pasti kenal **TLS** — itu yang bikin browser kamu nunjukin gembok 🔒 pas buka website, artinya komunikasi kamu-ke-server dienkripsi. Tapi TLS biasa itu **satu arah**: cuma **server** yang nunjukin "KTP" (sertifikat) ke kamu, supaya kamu yakin nggak lagi ngobrol sama situs palsu. **Kamu (client)** nggak perlu nunjukin KTP balik ke server.

**mTLS (mutual TLS)** artinya **dua arah** — bukan cuma server yang nunjukin KTP, **client juga wajib nunjukin KTP-nya**. Jadi di skripsi kamu: AMF nelepon AUSF, AMF harus nunjukin "ini saya, AMF yang sah" DAN AUSF juga harus nunjukin "ini saya, AUSF yang sah" — baru mereka boleh lanjut ngobrol, dan seluruh obrolan itu terenkripsi.

Ini persis yang dibutuhkan Zero Trust: setiap NF harus membuktikan identitasnya ke NF lain, setiap kali, bukan cuma dipercaya karena "sama-sama ada di dalam cluster".

**Konsekuensinya**: setiap kali dua NF mau ngobrol, ada proses tambahan (disebut *handshake*) di mana mereka saling tukar dan verifikasi KTP digital sebelum obrolan sesungguhnya dimulai. Proses tambahan inilah sumber utama "overhead" (perlambatan) yang kamu ukur di skripsi.

---

## 7. Bagaimana Istio Membuat mTLS Terjadi Otomatis? (Service Mesh & Sidecar)

Ini bagian yang sering bikin bingung, jadi saya jelasin pelan-pelan.

**Masalahnya**: kalau mau nerapin mTLS, biasanya kamu harus **mengubah kode program** tiap NF supaya dia tahu cara bikin sertifikat, cara verifikasi KTP orang lain, cara enkripsi, dll. Itu ribet dan berisiko — apalagi Open5GS itu proyek open-source yang nggak didesain dari awal buat itu.

**Solusi Istio**: alih-alih ubah kode NF, Istio "menyelipkan" sebuah program kecil bernama **Envoy** (disebut ***sidecar***, karena nemplok di samping tiap NF, ibarat sespan di samping motor) ke **setiap pod**. Semua trafik masuk/keluar dari pod NF **dipaksa lewat Envoy ini dulu** (pakai trik jaringan namanya *iptables interception* — pokoknya semua trafik "dibelokkan" otomatis tanpa NF-nya sadar). Envoy inilah yang urus semua hal soal mTLS: bikin sertifikat, verifikasi, enkripsi/dekripsi — NF Open5GS-nya sendiri **tidak tahu apa-apa**, dia kirim data biasa aja seperti biasa, Envoy yang diam-diam membungkusnya dengan enkripsi di belakang layar.

Jadi kalau AMF mau ngomong ke AUSF:
1. AMF kirim pesan biasa (nggak dienkripsi) ke Envoy-nya sendiri (di pod yang sama)
2. Envoy AMF enkripsi pesan itu + tempelin "KTP digital" AMF, kirim ke Envoy AUSF
3. Envoy AUSF cek KTP AMF valid nggak, dekripsi pesannya
4. Envoy AUSF kasih pesan yang udah "bersih" (nggak terenkripsi) ke AUSF
5. AUSF proses seperti biasa, nggak tau ada proses enkripsi barusan

**Kumpulan Envoy-Envoy ini (satu per pod) disebut *service mesh*.** Istio adalah salah satu *software* yang menyediakan dan ngatur jaringan Envoy ini (istiod adalah "otak" yang ngatur semua Envoy, kasih tau mereka sertifikat siapa yang valid, dll).

**Kenapa ini bikin lambat**: setiap paket sekarang harus lewat 2 Envoy tambahan (punya pengirim dan penerima) sebelum sampai ke NF aslinya, plus proses enkripsi/dekripsi dan verifikasi sertifikat. Itu semua makan waktu ekstra dan resource CPU/RAM ekstra — inilah yang kamu ukur.

**Kenapa nggak semua NF dipasangi Envoy**: UPF, MongoDB, WebUI, dan komponen simulasi radio (UERANSIM) sengaja **tidak** dikasih Envoy, karena mereka ngobrol pakai protokol yang bukan HTTP (GTP-U buat data internet, protokol database Mongo, protokol radio simulasi) — Envoy didesain buat protokol web (HTTP/HTTP2/gRPC), jadi kalau dipaksa masukin protokol lain, malah bisa rusak/nggak jalan.

---

## 8. Kubernetes Secukupnya Biar Paham Konteks

Kamu nggak perlu jadi ahli Kubernetes, tapi istilah-istilah ini muncul terus di laporan kamu:

- **Pod**: unit terkecil di Kubernetes, isinya satu atau lebih container yang jalan bareng. Contoh: pod AMF isinya container `open5gs-amf` + (setelah dikasih Istio) container `istio-proxy` (Envoy) — makanya kamu lihat status pod jadi "2/2" bukan "1/1" setelah di-mesh.
- **Deployment**: "resep" yang bilang ke Kubernetes "tolong jalankan pod kayak begini terus-menerus, kalau mati hidupkan lagi". AMF, AUSF, dll masing-masing punya satu Deployment.
- **Service**: alamat tetap (semacam "nomor kantor") buat ngehubungin sekumpulan pod, walau pod-nya sendiri bisa mati-hidup dan ganti alamat IP terus. Masalah yang kamu temuin (Open5GS pakai pod IP langsung, bukan Service) itu justru soal ini — Open5GS "melompati" mekanisme Service ini, langsung nyari alamat IP pod secara langsung, yang bikin Istio bingung.
- **Namespace**: cara ngelompokin resource, kayak folder. Kamu pakai namespace `open5gs` (buat 5G Core) dan `monitoring` (buat Prometheus/Grafana) terpisah.
- **k3s**: versi "ringan" dari Kubernetes, cocok buat laptop/single-node, yang kamu pakai buat cluster on-premises.

---

## 9. Kenapa Dibandingkan On-Premises vs Cloud (AKS)?

**On-premises** = infrastruktur yang kamu (atau operator telco) punya dan kontrol sendiri secara fisik — server ada di gedung sendiri, kamu yang atur semuanya dari nol.

**AKS (Azure Kubernetes Service)** = Kubernetes yang "disewa" dari Microsoft Azure — Microsoft yang urus sebagian besar hal teknis rumit (contoh: bagian *control plane* Kubernetes-nya dikelola otomatis), kamu tinggal pakai.

**Kenapa perbandingan ini penting buat industri**: operator telekomunikasi lagi rame-ramenya mempertimbangkan pindah dari infrastruktur sendiri ke cloud, karena katanya lebih fleksibel dan hemat biaya operasional. Tapi belum jelas: apakah biaya performa dari Zero Trust itu **sama** di kedua tempat, atau **beda**? Soalnya cloud punya karakteristik unik yang berpotensi mempengaruhi:
- **Virtualisasi jaringan (CNI) yang berbeda** — cara paket data "dibelokkan" di cloud beda mekanismenya dari di server fisik sendiri
- **"Noisy neighbor"** — di cloud, hardware fisik yang sama dipakai bareng-bareng banyak pelanggan lain (walau logically terpisah), jadi performa bisa keganggu tetangga yang lagi berat pemakaiannya, sesuatu yang nggak ada kalau server itu 100% punya kamu sendiri

Kalau ternyata overhead Zero Trust **jauh lebih besar** di AKS dibanding on-prem (atau sebaliknya), itu informasi penting banget buat operator yang lagi mikir mau pindah cloud atau nggak.

---

## 10. Metodologi: Apa yang Diukur dan Kenapa

| Metrik | Cara ukur | Kenapa penting |
|---|---|---|
| **Latency Registration & PDU Session** | Baca timestamp dari log UERANSIM, hitung selisih waktu antar-event | Langsung terasa dampaknya ke pengguna — kalau lambat, HP lama nyambung |
| **CPU/RAM per NF (app vs sidecar Envoy)** | Query Prometheus, bandingkan container app vs container istio-proxy | Nunjukin *resource cost* yang harus disediakan operator kalau mau pasang Zero Trust — makin besar, makin banyak server yang harus dibeli/disewa |
| **Throughput data-plane** | Test kirim data lewat iperf3 via tunnel UE | Mengecek apakah kecepatan internet pengguna kepengaruh — dugaan awal: **tidak**, karena UPF (yang ngalirin data) sengaja nggak dipasangi Istio |

**Kenapa 30 iterasi, bukan 1 kali ukur aja?** Karena performa komputer itu nggak konstan — ada noise, jitter, variasi kecil tiap kali dijalankan. Ngukur sekali aja bisa kebetulan dapat angka yang nggak representatif (kelewat cepat atau kelewat lambat). Dengan banyak sampel, kamu bisa hitung rata-rata yang lebih dipercaya, dan juga lihat sebaran datanya (p95, p99 — nilai di mana 95%/99% sampel ada di bawahnya, buat lihat kasus-kasus lambat yang jarang terjadi tapi tetap penting).

---

## 11. Kenapa Pakai Uji Mann-Whitney U, Bukan Uji Statistik Biasa (t-test)?

Uji statistik "standar" yang biasa diajarkan (*t-test*) punya syarat: data harus **berdistribusi normal** (bentuk kurva lonceng) dan idealnya nggak ada outlier ekstrem. Data latency di dunia nyata sering **tidak** begitu — biasanya condong (skewed), ada beberapa nilai yang jauh lebih lambat dari biasanya (outlier, misalnya karena kebetulan CPU lagi sibuk).

**Mann-Whitney U** adalah uji "nonparametrik" — nggak butuh asumsi data berbentuk lonceng. Cara kerjanya sederhana secara konsep: dia nggak bandingin angka rata-rata secara langsung, tapi **bandingin urutan (rank)** — dari gabungan semua data Tahap 1 + Tahap 2, apakah data Tahap 2 cenderung "lebih besar urutannya" dibanding Tahap 1 secara konsisten?

Di hasil kamu, nilai **U = 0** artinya: **setiap satu pun** sampel Tahap 2 (mTLS) lebih besar dari **setiap satu pun** sampel Tahap 1 (tanpa mTLS) — nggak ada yang tumpang tindih sama sekali. Ini disebut "separasi sempurna", bukti sangat kuat bahwa bedanya bukan kebetulan.

---

## 12. Rangkuman Temuan Sejauh Ini (Biar Kamu Bisa Cerita ke Pembimbing)

1. **Overhead mTLS itu nyata dan besar**: waktu attach total naik dari ~39ms jadi ~115ms (+194%), signifikan secara statistik.
2. **Sidecar Envoy makan resource lebih banyak dari NF-nya sendiri**: 3.67x CPU dan 3.32x RAM dibanding NF Open5GS yang diproteksinya — bukti bahwa "harga" Zero Trust itu bukan cuma soal waktu, tapi juga soal server yang harus disediakan.
3. **mTLS-nya nggak 100% jalan sempurna**: kamu nemuin bahwa karena Open5GS pakai pod IP langsung (bukan nama Service Kubernetes) buat sebagian komunikasi, sebagian trafik (jalur otentikasi UE) ternyata **tetap plaintext**, bukan benar-benar terenkripsi — walau tetap lewat Envoy. Ini temuan penting yang menunjukkan bahwa nerapin Zero Trust di sistem yang nggak didesain "cloud-native murni" dari awal itu ada friksi nyata, bukan cuma plug-and-play.
4. **Throughput data-plane kemungkinan tidak terpengaruh** (sedang diverifikasi) — karena UPF sengaja di luar cakupan mesh.

---

## 13. Daftar Istilah Singkat (Kalau Lupa)

| Istilah | Arti Simpel |
|---|---|
| SBA | Cara 5G Core disusun — komponen-komponen kecil yang saling telepon via HTTP |
| NF | Satu "petugas"/komponen di 5G Core (AMF, SMF, dst) |
| SBI | Jalur komunikasi antar-NF (pakai HTTP/2) |
| Zero Trust | Prinsip "jangan percaya siapa pun tanpa verifikasi", walau sama-sama "orang dalam" |
| mTLS | Verifikasi identitas + enkripsi dua arah (client dan server sama-sama nunjukin KTP) |
| Service Mesh | Jaringan proxy (Envoy) yang nempel di tiap pod buat urus mTLS otomatis |
| Sidecar | Container tambahan (Envoy) yang nemplok di pod yang sama dengan NF |
| Istio | Software yang ngatur dan ngasih perintah ke semua sidecar Envoy |
| PeerAuthentication | Aturan di Istio yang nentuin: trafik WAJIB mTLS (STRICT) atau BOLEH plaintext juga (PERMISSIVE) |
| Overhead | Biaya tambahan (waktu/resource) akibat suatu mekanisme — di sini akibat mTLS |
| k3s | Kubernetes versi ringan, dipakai buat cluster on-prem kamu |
| AKS | Kubernetes yang disewa dari Azure (cloud) |
