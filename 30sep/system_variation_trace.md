# Penelusuran variasi sistem di luar jumlah UE

## Ruang lingkup

Analisis ini menelusuri data historis load sweep on-premises pada `results/load_sweep_raw_20260922-130816.csv` (1–16 UE) dan `results/load_sweep_raw_20260923-141752.csv` (32 UE). Kedua akuisisi memuat baseline tanpa mTLS dan SBI mTLS PERMISSIVE, masing-masing 20 run per beban. Angka di sini berasal dari catatan per-UE di dalam run; UE dalam run yang sama bukan replikasi independen.

Untuk menemukan titik yang patut diperiksa, saya menandai catatan dengan PDU latency >=200 ms. Ambang ini hanya penyaring deskriptif, bukan batas performa yang sudah ditetapkan sebelumnya dan bukan bukti kegagalan.

## Temuan yang terukur

- Ada 80 catatan UE dengan PDU latency >=200 ms dari 2.520 catatan UE. Kejadian tersebar di kedua kondisi dan beban 1–16 UE, bukan hanya di satu konfigurasi.
- Pada 1 UE, PDU latency berada di rentang 214–222 ms untuk baseline (20/20 run) dan 229–237 ms untuk mTLS (20/20 run). Registration median masing-masing 25 ms dan 68 ms. Jadi waktu tambahan pada contoh ini terutama berada di tahap setelah Registration, yakni PDU session establishment.
- Pada 2 UE, terdapat run yang kedua UE-nya sama-sama memiliki PDU latency tinggi: baseline run 3 (214 dan 218 ms) serta run 6 (220 dan 214 ms); mTLS run 5 (229 dan 234 ms). Registration tetap 23–25 ms di dua run baseline tersebut. Ini adalah ko-kejadian dalam satu batch, sehingga masuk akal untuk menyelidiki komponen/jalur yang dipakai bersama.
- Pada 8 UE mTLS, run 19 memiliki tiga UE dengan PDU latency 240, 246, dan 247 ms, sementara lima lainnya 35–52 ms. Artinya tidak setiap lonjakan bersifat satu batch penuh; variasi dapat mengenai sebagian UE saja.
- Di beban 4, 8, dan 16, banyak catatan >=200 ms terjadi hanya pada satu UE dalam satu run. Pada 32 UE tidak ada catatan PDU >=200 ms menurut penyaring ini. Maka pola ini tidak membentuk hubungan sederhana “makin banyak UE, makin tinggi PDU latency”.

CSV [system_variation_pdu_spikes.csv](../results/system_variation_pdu_spikes.csv) berisi setiap catatan yang melewati penyaring beserta timestamp run, IMSI, Registration/PDU/total latency, dan jumlah UE dalam run yang ikut melewati ambang.

## Apa yang belum bisa disimpulkan

Data membuktikan lokasi waktunya sering berada pada tahap PDU dan menunjukkan beberapa kejadian bersama dalam satu run; data tidak merekam tindakan internal yang memicu jeda tersebut. Hipotesis seperti respons tertunda dari SMF/UPF, signaling/resource bersama, atau perilaku timer perlu diuji dengan log bertimestamp dan event yang sejalan dengan run. Tidak satu pun boleh dinyatakan sebagai akar sebab dari CSV latency saja.

CSV historis tidak menyimpan log UERANSIM mentah per run, retry/timer NAS, status/restartCount pod UE per run, event Kubernetes per run, atau metrik host dengan resolusi selama attach. Snapshot resource pasca-run tersedia, tetapi tidak menangkap lonjakan singkat pada saat prosedur berjalan; karena itu tidak dapat menyingkirkan bottleneck sesaat.

Laporan preflight 24 September 2026 mencatat masalah terpisah saat perpindahan ke baseline: T3511 UE habis, asosiasi SCTP gNB–AMF terputus, dan pemilihan AMF gagal. Kampanye itu berhenti sebelum pengukuran. Gejala tersebut membuktikan sistem pernah menunjukkan transisi teknis di luar perubahan jumlah UE, tetapi waktunya berbeda dan tidak menjelaskan kejadian PDU pada data 22–23 September. Rinciannya ada di [laporan preflight](../reports/load_sweep_diagnostic_preflight_20260924.md).

Pengamatan cluster pada 29 September juga bukan kondisi eksperimen historis: ada restart pod/event HPA dan kegagalan Registration yang diamati saat pemeriksaan langsung. Ini tidak boleh dipakai untuk menerangkan hasil 22–23 September tanpa log yang sinkron.

## Jawaban untuk pertanyaan dosen

Jawaban yang aman: **“Ya, data memperlihatkan variasi sistem yang tidak dapat dijelaskan hanya oleh jumlah UE: lonjakan umumnya berada pada tahap PDU, terjadi di baseline maupun mTLS, dan pada beberapa run mengenai beberapa UE secara bersamaan. Namun penyebab teknis spesifiknya belum dapat diisolasi karena log prosedur, event, status pod, dan telemetri saat run tidak direkam. Karena itu hasil ini dilaporkan sebagai variasi empiris sistem, bukan diklaim sebagai efek pasti mTLS atau satu komponen tertentu.”**

Untuk benar-benar menelusuri penyebab, kampanye instrumentasi satu kali perlu menyimpan log UE/gNB/AMF/SMF/UPF bertimestamp, event dan status/restartCount pod, serta CPU/memori berkala selama run, kemudian mencocokkan waktunya dengan Registration dan PDU. Preflight harus memastikan baseline attach stabil dahulu. Karena kampanye 24 September gagal sebelum run, data penyebab baru belum ada; jangan mengulang jumlah run tanpa batas.
