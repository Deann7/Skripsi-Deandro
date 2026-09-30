# Kampanye diagnostik load UE on-premises (20260929-191449)

Kampanye ini mengulang beban terpilih 2 dan 8 UE, masing-masing 10 run pada baseline dan SBI mTLS PERMISSIVE. Unit utama analisis adalah run: terlebih dahulu dihitung median dan p95 UE di dalam run, lalu diringkas antar-run. Semua 40 run tercatat; 200/200 UE attach berhasil. Hasil ini adalah kampanye diagnostik terpisah dan tidak menggantikan load sweep utama 1–32 UE.

## Hasil run-level

Median/SD/P95 di kolom median merujuk pada distribusi median per run. `P95 median/run` adalah median dari p95 tiap run. CI 95% untuk median diperoleh dengan bootstrap 20.000 resample atas 10 run; satu run adalah satu unit resampling.

| Beban | Kondisi | Attach | Median total (ms) | SD median-run (ms) | P95 median-run (ms) | Median p95 total/run (ms) | Median registration (ms) | Median PDU (ms) | Median p95 PDU/run (ms) |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 | baseline_no_mtls | 20/20 | 40.5 | 60.9 | 146.7 | 44.1 | 23.2 | 15.0 | 15.0 |
| 8 | baseline_no_mtls | 80/80 | 56.5 | 7.8 | 65.2 | 125.2 | 36.0 | 18.8 | 86.0 |
| 2 | sbi_mtls_permissive | 20/20 | 109.2 | 9.4 | 127.2 | 118.5 | 70.2 | 39.0 | 39.9 |
| 8 | sbi_mtls_permissive | 80/80 | 120.2 | 9.1 | 128.1 | 191.5 | 82.5 | 34.2 | 107.2 |

## Overhead mTLS terhadap baseline

Persentase dihitung dari median latency per run antar kondisi; bootstrap tidak memasangkan run dengan nomor yang sama karena kondisi diukur berurutan.

| UE | Baseline median (ms) | mTLS median (ms) | Selisih (ms), CI 95% | Overhead %, CI 95% |
|---:|---:|---:|---:|---:|
| 2 | 40.5 | 109.2 | 68.8 (63.2–78.2) | 169.8% (150.6–213.7%) |
| 8 | 56.5 | 120.2 | 63.8 (49.5–69.0) | 112.8% (82.1–130.1%) |

Kenaikan median total attach pada mTLS terutama terlihat pada Registration: median Registration berubah dari 23.2 ke 70.2 ms pada 2 UE dan dari 36.0 ke 82.5 ms pada 8 UE. Median PDU berubah dari 15.0 ke 39.0 ms pada 2 UE dan 18.8 ke 34.2 ms pada 8 UE. Ini perbedaan empiris antara blok kondisi berurutan, bukan bukti kausal yang terisolasi karena urutan tidak diacak.

## Resource selama run

Angka berikut adalah median antar-run dari rata-rata snapshot berkala di dalam run; kategori aplikasi NF tidak termasuk UPF. Tiap run menghasilkan median 2–4 snapshot, sehingga ini telemetri kasar dan tidak menyingkirkan spike yang lebih singkat.

| UE | Kondisi | NF app CPU mCPU | NF app RAM MiB | Sidecar CPU mCPU | Sidecar RAM MiB | UPF CPU/RAM |
|---:|---|---:|---:|---:|---:|---:|
| 2 | baseline_no_mtls | 16.5 | 183.5 | — | — | 1.0/24.0 |
| 8 | baseline_no_mtls | 38.5 | 198.125 | — | — | 1.0/24.0 |
| 2 | sbi_mtls_permissive | 16.666 | 185.334 | 41.666 | 332.0 | 1.0/25.0 |
| 8 | sbi_mtls_permissive | 44.334 | 199.0 | 79.0 | 315.833 | 1.0/25.0 |

## Penelusuran gejala teknis

Penyaring deskriptif PDU >=200 ms menemukan 16 catatan UE: baseline 2 UE 2/20, baseline 8 UE 8/80, mTLS 2 UE 0/20, dan mTLS 8 UE 6/80. Kejadian terdapat di kedua kondisi, tetapi pada sampel ini tidak muncul di 2 UE mTLS. Semua UE pada semua run tetap sukses.

Di log UERANSIM ada pesan `Cell selection failure ... no SI` sebelum sebagian attach berhasil. Pesan ini muncul pada 1/10 run baseline 2 UE, 6/10 baseline 8 UE, 0/10 mTLS 2 UE, dan 6/10 mTLS 8 UE. Ada 26 kejadian pada UE individual; pada seluruh kejadian yang memiliki RRC lanjutan, permintaan RRC berikutnya terlihat 2.500–2.501 ms setelah pesan itu. Ini perilaku sistem awal yang konkret dan muncul pada kedua kondisi, lebih sering pada beban 8 UE. Namun, dari 16 UE dengan PDU >=200 ms, hanya 6 UE yang sama juga memiliki pesan cell-selection tersebut, sehingga tidak menjelaskan mayoritas lonjakan PDU.

Pada contoh baseline 2 UE run 10, kedua UE memiliki PDU latency 213 dan 219 ms. Registration hanya 14 dan 17 ms. Log UE menunjukkan request PDU diikuti keberhasilan sekitar 213–219 ms kemudian; log AMF/SMF/UPF pada window yang tersimpan tidak menunjukkan error/retry, dan event Kubernetes run hanya menunjukkan lifecycle normal pod UE. Sampel CPU aplikasi NF pada run itu sekitar 17 mCPU (UPF terpisah 1 mCPU); tidak terlihat lonjakan CPU pada tiga interval sampel. Ini melokalisasi jeda ke interval prosedur PDU, tetapi bukan akar penyebabnya.

Cell-selection `no SI` dapat terjadi sebelum RRC pertama. Karena definisi latency Registration dimulai dari RRC Setup Request, jeda 2.5 detik tersebut tidak masuk ke Registration atau total attach latency yang dilaporkan. Jadi metrik yang ada mengukur prosedur dari RRC, bukan keseluruhan waktu sejak UE pod mulai berjalan; keterbatasan ini perlu dijelaskan jika membahas keterlambatan awal.

### Kesimpulan

**Kampanye ulang berhasil menangkap variasi yang dapat ditelusuri sebagian, tetapi penyebab lonjakan PDU belum terisolasi.** Lonjakan tetap hadir pada kedua kondisi; mayoritas tidak disertai log retry/error core, restart pod UE, warning event Kubernetes, atau kenaikan resource yang terlihat. Cell-selection no-SI menjelaskan sebagian keterlambatan sebelum RRC untuk sebagian UE, bukan jeda PDU itu sendiri. Dengan demikian bukti saat ini mendukung deskripsi empiris variasi tahap PDU, bukan klaim bahwa mTLS atau komponen tertentu menyebabkan jeda. Sampel yang ditambah menunjukkan variasi masih muncul tanpa tanda teknis yang jelas; sesuai batas berhenti, tidak perlu menambah repetisi lagi kecuali dosen secara khusus meminta hipotesis akar sebab baru.

## Catatan interpretasi dan keterbatasan

- Run diukur berurutan dalam blok kondisi (baseline lalu mTLS), jadi selisih dapat dipengaruhi drift waktu; tidak ada randomisasi urutan pada kampanye ini.
- Hanya 10 run per sel; CI lebar dan hasil bersifat diagnostik. Tidak ada kegagalan attach yang teramati, bukan bukti peluang kegagalan nol.
- Telemetri `kubectl top` diambil rata-rata sekitar 2–4 snapshot selama tiap run; cukup untuk melihat keadaan kasar, tidak untuk menyingkirkan spike sub-detik. HPA berstatus CPU `<unknown>` karena CPU request beberapa container tidak disetel, meskipun `kubectl top` sendiri menyediakan metrik.
- Rollout perpindahan kondisi dan pemulihan menghasilkan restart/Readiness warning di luar run ukur. Run dimulai setelah warm-up sukses; event ini tidak dihitung sebagai event dalam run.
- mTLS coverage dicatat sebagai log Envoy mentah dan hitungan parser per titik; cakupan berisi trafik pada window beban dan bukan hanya request attach UE.

## Artefak

- Raw attach: `results/load_sweep_diagnostic_raw_20260929-191449.csv`
- Diagnostik per run: `results/load_sweep_diagnostic_runs_20260929-191449.csv`
- Analisis satu baris per run: `results/load_sweep_diagnostic_run_level_analysis_20260929-191449.csv`
- Ringkasan dan CI: `results/load_sweep_diagnostic_summary_20260929-191449.csv`
- Efek kondisi: `results/load_sweep_diagnostic_effects_20260929-191449.csv`
- Resource timeseries: `results/load_sweep_diagnostic_resource_timeseries.csv`
- Raw log UE: `results/load_sweep_diagnostic_logs/<condition>/ue<load>_run<nn>.log`
- Raw log NF: `results/load_sweep_diagnostic_core_logs/<condition>/ue<load>_run<nn>/`
- Raw log Envoy: `results/load_sweep_diagnostic_envoy_logs/`
- Kubernetes events: `results/load_sweep_diagnostic_events.jsonl`
- Script analisis: `scripts/analyze_onprem_diagnostic_campaign.py`
