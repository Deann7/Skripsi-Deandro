# Review Kritis — BAB 1 (Pendahuluan) & BAB 2 (Tinjauan Pustaka)

*Reviewer: multi-perspektif (validitas metodologis, akurasi domain/sitasi, kualitas bahasa, devil's advocate). Review awal: draft per 2026-08-25. **Update 2026-08-29**: semua PDF sumber diverifikasi langsung dari folder `Referensi/` (ternyata sudah dikumpulkan lengkap oleh mahasiswa), dan seluruh masalah 🔴 kritis + 🟠 mayor di bawah sudah diperbaiki langsung di naskah — lihat status di tiap poin.*

---

## Status Perbaikan (Update 2026-08-29)

| # | Masalah | Status |
|---|---|---|
| 1 | Path SLR tidak ada | ✅ Diperbaiki — semua rujukan kini mengarah ke `Referensi/Data-Skripsi-main/SLR-ZeroTrust-5G-AKS/` (lokasi sebenarnya) |
| 2 | Sitasi belum diverifikasi | ✅ Diverifikasi — 16 PDF sumber dicek langsung, semua asli. Bonus: ditemukan paper IEEE MILCOM 2024 (Kulkarni & Fahmy) yang belum disitasi, dan paper Atalay dkk. (2023) — keduanya sudah ditambahkan ke Bab 2 |
| 3 | Gaya sitasi Bab 1 vs Bab 2 tidak konsisten | ✅ Diperbaiki — Bab 1 sekarang pakai `[17]` bergaya Vancouver sama seperti Bab 2 |
| 4 | Gaya sitasi (Vancouver) belum dikonfirmasi ke pembimbing | ⚠️ **Masih perlu kamu lakukan** — bukan sesuatu yang bisa saya putuskan |
| 5 | Dua skema penomoran sitasi belum digabung | ⚠️ **Masih perlu di-renumber saat Daftar Pustaka final** — sudah dicatat eksplisit di catatan draft Bab 2 |
| 6 | Kalimat "extension" duplikat Bab 1 & 2 | ✅ Diperbaiki — kedua kalimat sekarang berbeda redaksi |
| 7-9 | Kalimat pembuka kepanjangan, pola em-dash, placeholder gambar | ⚠️ **Belum disentuh** — ini murni soal gaya/kelengkapan visual, aman ditunda sampai draft mendekati final |

**Tambahan di luar review awal**: Bab 1 sekarang punya subbab **1.3 Hipotesis Penelitian** yang sebelumnya hilang sama sekali (padahal wajib ada di template UI) — isinya hipotesis non-obvious (non-monotonic overhead, titik crossover, disparitas tail latency) yang sudah pernah didiskusikan dengan pembimbing (lihat `Referensi/.../Jawaban-Urgensi-dan-Hipotesis.md`) tapi belum pernah masuk ke naskah bab itu sendiri. Latar Belakang juga diperkuat dengan 3 sitasi urgensi industri (GSMA, Telecoms.com, Nokia/GlobalData) yang sebelumnya cuma dipakai untuk jawab pembimbing secara lisan/terpisah.

---

## Ringkasan Editorial

**Kualitas dasar sudah kuat**: struktur mengikuti sistematika UI persis, argumentasi gap penelitian koheren, klaim teknis (NF, SBI, prosedur Registration/PDU Session) akurat dan konsisten dengan apa yang benar-benar diimplementasikan di eksperimen. Tapi ada **1 masalah kritis** dan beberapa masalah mayor yang **wajib** dibereskan sebelum diserahkan ke pembimbing — bukan soal gaya, tapi soal hal yang bisa langsung membuat pembimbing/penguji kehilangan kepercayaan pada keseluruhan naskah.

---

## 🔴 KRITIS — wajib dibereskan sebelum diserahkan

### ✅ SELESAI — 1. Sumber SLR yang dirujuk berulang kali **tidak ada** di path yang disebut

Bab 1 (baris 15) dan Bab 2 (baris 3, dan berkali-kali di isi) merujuk `literature/slr-kajian-literatur.md`. File ini **tidak ada** di folder `naskah/` maupun di manapun dalam `~/skripsi`. File yang sebenarnya ada judulnya beda dan lokasinya di `~/Downloads/Laporan Kajian Literatur (Systematic Literature Review).md`.

**Kenapa ini serius**: kalau pembimbing coba buka rujukan itu (hal yang sangat mungkin dilakukan karena disebut sebagai sumber utama Bab 2), filenya tidak ketemu. Ini kesalahan yang gampang sekali dideteksi dan akan langsung menurunkan kepercayaan terhadap kerapian kerja kamu secara keseluruhan.

**Perbaikan**: pindahkan/salin file dari Downloads ke `~/skripsi/literature/slr-kajian-literatur.md` (buat folder `literature/` di dalam repo skripsi), atau perbaiki semua path rujukan di Bab 1 & 2 supaya menunjuk ke lokasi yang benar.

### 2. Sitasi hasil pencarian AI **belum diverifikasi manual** — ini risiko akademik terbesar di seluruh naskah

Bab 2 mengutip 19 sumber (16 dari SLR + 3 standar tambahan), termasuk beberapa arXiv preprint dengan ID spesifik (2503.11659, 2411.02267, 2105.02334, **2602.04238**) dan klaim angka yang sangat presisi dari disertasi Kulkarni (2025) — "*latensi 28–32% lebih rendah dan CPU 75% lebih rendah*".

Saya (Claude) **tidak punya akses internet** dari environment ini untuk memverifikasi apakah paper-paper ini benar-benar ada dan benar-benar mengatakan apa yang diklaim. Dokumen SLR sumbernya sendiri kelihatan disusun lewat proses pencarian berbantuan AI (mengikuti kerangka PRISMA otomatis). **Model bahasa punya kecenderungan nyata untuk mengarang paper yang kedengarannya masuk akal** (nama penulis, judul, ID arXiv yang formatnya benar tapi tidak eksis) — ini bukan tuduhan bahwa itu terjadi di sini, tapi risiko yang HARUS diverifikasi sebelum submit, bukan diasumsikan benar.

**Ada 1 kejanggalan konkret yang saya temukan**: entri nomor 6 di matriks SLR ("*Post-Quantum Identity-Based TLS...*", arXiv 2602.04238) **tidak punya nama penulis** — cuma ditulis "(2026)". Preprint arXiv normal selalu punya daftar penulis. Ini pertanda proses pencarian tidak benar-benar mengambil metadata lengkap dari sumber asli.

**Perbaikan (wajib, bukan opsional)**:
- Buka satu per satu URL/DOI dari 19 sitasi di Bab 2 — pastikan paper itu benar-benar ada, penulisnya benar, dan klaim yang dikutip memang ada di paper itu (bukan cuma di ringkasan hasil SLR).
- **Prioritas tertinggi**: disertasi Kulkarni (2025) — ini rujukan yang paling berat dipakai (jadi dasar framing "penelitian ini adalah perluasan dari Kulkarni"). Cari langsung di ProQuest/Purdue e-Pubs, baca sendiri Bab 4-nya, konfirmasi angka 28–32% dan 75% itu benar persis seperti yang dikutip.
- Cari nama penulis yang hilang untuk entri [6], atau buang sumber itu kalau tidak bisa dikonfirmasi.

---

## 🟠 MAYOR — akan ditanyakan/dikoreksi pembimbing kalau tidak dibenahi

### 3. Gaya sitasi tidak konsisten antar-bab

Bab 1 baris 7 pakai format `[rujuk 3GPP TS 23.501]` — ini bukan format sitasi apa pun dari 6 gaya yang diperbolehkan pedoman UI (APA/MLA/Vancouver/Harvard/Chicago/Turabian). Bab 2 mengutip standar yang **sama** (3GPP TS 23.501) dengan format `[17]` (gaya Vancouver/nomor). **Perbaikan**: ganti jadi `[17]` di Bab 1 juga, dan pastikan penomoran [17]+ di Bab 1 nanti konsisten dengan urutan final di Bab 2/Daftar Pustaka.

### 4. Gaya sitasi bernomor (Vancouver) belum dikonfirmasi ke pembimbing/prodi

Seperti sudah saya sebut sebelumnya — pedoman UI membolehkan 6 gaya sitasi dan prodi yang menentukan. Draft ini sudah jalan dengan gaya nomor di seluruh Bab 2. **Konfirmasi ini SEKARANG ke pembimbing**, sebelum bab-bab lain ditulis dengan gaya yang sama — mengubah gaya sitasi di tengah jalan setelah beberapa bab selesai jauh lebih mahal daripada konfirmasi di awal.

### 5. Dua skema penomoran sitasi yang belum digabung

Catatan draft sendiri di Bab 2 bilang: "*Nomor sitasi [1]-[16] mengikuti nomor pada matriks literatur SLR; [17] ke atas adalah rujukan standar tambahan*" — ini dua skema penomoran terpisah yang kebetulan tidak tabrakan sekarang, tapi begitu Daftar Pustaka final digabung (harus alfabetis/urut sesuai gaya yang dipilih), semua nomor sitasi di seluruh naskah (termasuk bab-bab yang belum ditulis) harus di-renumber ulang secara konsisten. Catat ini sebagai to-do eksplisit, jangan sampai lupa saat semua bab sudah selesai.

### 6. Kalimat framing "extension" diulang nyaris identik di Bab 1 dan Bab 2

Bab 1 baris 17: *"...penelitian ini diposisikan sebagai perluasan (extension) dari metodologi pengukuran overhead Zero Trust yang telah divalidasi oleh Kulkarni (2025), dengan menambahkan dimensi perbandingan platform (AKS vs Kubernetes on-premises)..."*

Bab 2 baris 160: kalimat yang **hampir kata-per-kata sama**.

Pengulangan argumen antar-bab itu wajar (memang harus konsisten), tapi pengulangan kalimat yang nyaris identik terlihat seperti copy-paste, bukan sintesis ulang. Tulis ulang salah satunya dengan kalimat berbeda meski makna sama.

---

## 🟡 MINOR — kualitas bahasa & gaya

### 7. Kalimat pembuka Bab 1 terlalu panjang

Baris 7 adalah satu kalimat majemuk sangat panjang dengan 2 tanda kurung dan 1 sitasi di akhir. Pecah jadi 2 kalimat untuk keterbacaan — kalimat pembuka bab sebaiknya yang paling mudah dicerna, bukan paling padat.

### 8. Pola tanda pisah em-dash (—) dipakai sangat sering

Saya hitung 15+ konstruksi "X — Y — Z" di kedua bab (mis. Bab 1 baris 7, 9, 13; Bab 2 baris 13, 60, 68, 82, dst.). Pola ini bukan salah secara tata bahasa, tapi penggunaannya yang sangat berulang bisa terbaca "khas draft dibantu AI" oleh pembaca yang jeli. Mengingat pedoman UI **mewajibkan** pengungkapan jujur soal pemakaian AI (lihat catatan saya sebelumnya) — ini bukan soal menyembunyikan, tapi soal memastikan kamu bisa **menjelaskan dan mempertanggungjawabkan setiap kalimat dengan bahasamu sendiri** saat sidang. Saran: baca ulang tiap paragraf, tulis ulang beberapa kalimat dengan strukturmu sendiri, variasikan pola kalimat.

### 9. Placeholder gambar sudah ditandai jelas — bagus, tapi jangan sampai kelupaan

Ringkasan kebutuhan gambar di akhir Bab 2 sudah rapi (4 gambar, prioritas jelas). Pastikan ini benar-benar dibuat sebelum draft dianggap final — bab dengan banyak "[Gambar X — belum dibuat]" akan terlihat sangat belum selesai di mata pembimbing meski isinya sudah matang.

---

## ✅ Yang sudah kuat (tidak perlu diubah)

- Struktur Bab 1 cocok 100% dengan sistematika resmi UI (Latar Belakang → Rumusan Masalah → Tujuan → Manfaat → Ruang Lingkup → Sistematika).
- Klaim teknis tentang NF, SBI, prosedur Registration/PDU Session — akurat dan match dengan apa yang benar-benar dijalankan di eksperimen (saya cross-check ke `reports/tahap1-baseline.md` dan `tahap2-mtls.md`).
- Temuan soal *service discovery* berbasis pod IP (Bagian 2.1.2) adalah insight teknis yang **benar-benar valid** — ini ditemukan langsung dari debugging nyata di eksperimen, bukan klaim dari literatur, jadi tidak perlu diverifikasi ke sumber luar.
- Tabel 2.2 (peta posisi penelitian) logikanya konsisten dengan matriks SLR sumber — tidak ada distorsi data antara SLR asli dan yang ditulis di Bab 2.
- Ruang lingkup penelitian (Bab 1 §1.5) jujur soal keterbatasan (skala lab, PERMISSIVE bukan STRICT, dll.) — sikap ini justru memperkuat kredibilitas, bukan melemahkan.

---

## 🎯 Devil's Advocate — pertanyaan yang harus siap kamu jawab di sidang

**"Novelty penelitian ini kan cuma menggabungkan dua hal yang masing-masing sudah pernah diteliti (benchmark cloud vs on-prem, dan overhead ZT di satu cluster) — apa kontribusinya lebih dari sekadar 'belum ada yang kebetulan menggabungkan dua knob ini'?"**

Bab 1 §1.4 (Manfaat Penelitian) sudah punya jawaban parsial (relevansi praktis buat operator telko yang evaluasi migrasi cloud), tapi siapkan jawaban yang lebih tajam: kenapa irisan spesifik ini penting secara akademis, bukan cuma "belum pernah dilakukan". Contoh argumen yang bisa diperkuat: karakteristik infrastruktur cloud (CNI virtual, noisy neighbor, virtualisasi bertingkat) punya alasan teoretis untuk berinteraksi berbeda dengan overhead mTLS dibanding bare-metal — ini bukan cuma "kombinasi baru", tapi ada hipotesis mekanistik di baliknya yang belum diuji siapa pun. Pertegas argumen ini di Bab 1 kalau belum cukup eksplisit.

---

## Prioritas Tindak Lanjut

1. **Sekarang**: pindahkan file SLR ke path yang benar dalam repo.
2. **Sebelum lanjut nulis bab lain**: konfirmasi gaya sitasi (Vancouver/nomor) ke pembimbing.
3. **Sebelum serahkan draft ke pembimbing**: verifikasi manual semua 19 sitasi Bab 2 satu per satu, terutama disertasi Kulkarni (2025).
4. **Sebelum draft final**: perbaiki sitasi placeholder Bab 1, tulis ulang kalimat "extension" yang duplikat, buat 4 gambar yang sudah direncanakan, kurangi pola em-dash berulang.
