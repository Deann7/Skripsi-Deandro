# Penilaian reviewer internal — draf artikel IEEE

**Keputusan simulasi:** *major revision* bila langsung diajukan sebagai artikel jurnal, tetapi naskah sudah layak menjadi draf yang dibahas dengan pembimbing. Penilaian ini menyangkut kekuatan bukti dan kecocokan venue; status Q3/Q4 dan penerimaan publikasi tidak dapat dipastikan dari naskah atau template.

## Yang sudah kuat

- Pertanyaan penelitian terukur: perubahan latency, keberhasilan attach, CPU/RAM, dan cakupan keamanan saat beban UE berubah.
- Unit replikasi load sweep adalah **run**, bukan UE individual. Naskah memisahkan p95 dalam run dari p95 antar-run dan menyatakan CI bootstrap sebagai interval per titik.
- Hasil utama disajikan bersama batasnya: semua attach yang diamati berhasil hingga 32 UE, overhead latency tidak monoton, dan CPU sidecar naik pada sesi 1–16 UE. Titik 32 UE diberi label sesi berbeda.
- Pilot host melaporkan seluruh fase termasuk hasil mesh yang tidak membaik konsisten; spike sekitar 200 ms dilokalisasi secara temporal tanpa mengklaim penyebab yang belum terbukti.
- Konfigurasi keamanan disebut **Istio PERMISSIVE**, dengan trafik plaintext/passthrough dan denominator coverage dijelaskan. Naskah tidak menyebutnya mTLS penuh.
- Daftar pustaka kini berisi 30 entri yang semuanya disitir, termasuk 25 sumber dari daftar pustaka skripsi. Artikel jurnal yang tersedia diprioritaskan dibanding versi preprint; contoh: tinjauan Gambo dan Almulhem diperbarui ke *Journal of Network and Systems Management* 2026. Tahun sumber GSMA diperbaiki menjadi 2025 dan nama penulis tesis Cicchiello diperbaiki.

## Temuan mayor sebelum pengajuan jurnal

1. **Biaya mTLS kriptografis belum terisolasi.** Perbandingan baseline versus mesh PERMISSIVE mencampur efek proxy, routing, dan TLS. Artikel kini secara konsisten menyebut hasil sebagai biaya *konfigurasi mesh yang diuji*. Jika venue menuntut klaim biaya mTLS murni, perlu kondisi kontrol sidecar tanpa mTLS.
2. **Generalisasi lintas platform masih terbatas.** AKS hanya memiliki pengukuran awal dua UE; load sweep dan pilot host hanya on-premises. Kedekatan overhead rata-rata awal tidak membuktikan kesetaraan platform. Artikel sudah menghindari klaim kesetaraan dan tidak memproyeksikan kurva beban on-premises ke AKS.
3. **Mekanisme spike sekitar 200 ms belum teridentifikasi.** Log membatasi interval sebelum AMF mencatat Registration Complete, tetapi tidak membedakan transport, scheduling, atau waktu logging. Pilot hanya lima run per kondisi/fase dan urutannya tetap. Jangan menyebut penghentian service atau governor sebagai penyebab terkonfirmasi sampai ada capture/trace saat spike.
4. **Audit cakupan historis terbatas.** Raw log Envoy load sweep tidak tersedia; persentase historis tidak sebanding dengan pilot yang memakai parser dan jendela observasi lain. Coverage pilot adalah klasifikasi request berdasarkan route/konfigurasi/respons, bukan bukti paket untuk setiap hop.

## Temuan minor dan kualitas rujukan

- Selisih dua kampanye pada beban dua UE cukup besar: median run awal on-premises 37,75/108,75 ms dan load sweep berikutnya 62,0/169,0 ms untuk baseline/mesh. Artikel kini menyajikan angka ini sebagai variasi antarsesi, bukan menggabungkan keduanya.
- Jumlah transfer throughput tidak sama pada on-premises (sembilan baseline valid versus sepuluh mesh); naskah kini menyebutkannya.
- Daftar 30 rujukan memenuhi permintaan memasukkan seluruh sumber skripsi, tetapi berisi beberapa tesis, preprint, dan tiga sumber industri. Dalam versi untuk venue tertentu, reviewer kemungkinan lebih menyukai rujukan jurnal/konferensi yang paling langsung relevan dan bisa meminta sumber industri dipangkas. Sumber industri di artikel hanya dipakai untuk konteks, bukan pembuktian hasil eksperimen.
- Template saat ini adalah **IEEE conference**, sedangkan jurnal IEEE atau jurnal Scopus Q3/Q4 tertentu dapat meminta template, panjang, serta struktur berbeda. Periksa panduan venue sebelum submission.

## Pemeriksaan yang telah dilakukan

Naskah dikompilasi lokal menjadi delapan halaman dua kolom dengan Tectonic/XeTeX. Tidak ada rujukan sitasi yang hilang, entri pustaka yang tidak disitir, contoh teks template, atau peringatan teks melampaui kolom. Overleaf dengan pdfLaTeX dapat menghasilkan sedikit perbedaan tata letak; PDF final tetap perlu diperiksa di sana.
