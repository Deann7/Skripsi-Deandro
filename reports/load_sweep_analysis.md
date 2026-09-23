# Analisis Load Sweep On-Premises

Analisis ini memakai run sebagai unit eksperimen: tiap run berisi satu attach serentak untuk seluruh UE pada titik beban. Latensi diringkas dulu dalam tiap run; CPU/RAM dijumlahkan per kategori dalam satu snapshot per run. Interval kepercayaan 95% adalah percentile bootstrap 20.000 resample atas 20 run, dengan seed tetap. Tidak ada UE individual yang diperlakukan sebagai replikasi independen.

Data berasal dari dua akuisisi yang berbeda: 1–16 UE (`20260922-130816`) dan titik tambahan 32 UE (`20260923-141752`). Oleh sebab itu tren 16 ke 32 UE adalah pembandingan lintas sesi, bukan satu eksperimen acak yang sepenuhnya diblok dan dapat dipengaruhi drift waktu/host.

## Latensi dan keberhasilan attach

Ringkasan utama berikut melaporkan median dari statistik per-run. CI merujuk pada estimasi median run-level; success rate diringkas sebagai rata-rata proporsi sukses per run. P95/P99 adalah median dari p95/p99 UE dalam setiap run.

| UE | Kondisi | Sukses UE | Run semua sukses | Median total ms (95% CI) | p95 per-run ms (95% CI) | p99 per-run ms | Median registration ms | Median PDU ms |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | Baseline | 20/20 (100.0%) | 20/20 run (Wilson 95% 83.9–100.0%) | 242.0 (241.0–243.5) | 242.0 (241.0–243.5) | 242.0 | 25.0 | 217.0 |
| 1 | SBI mTLS permissive | 20/20 (100.0%) | 20/20 run (Wilson 95% 83.9–100.0%) | 301.5 (300.0–303.0) | 301.5 (300.0–303.0) | 301.5 | 68.0 | 232.5 |
| 2 | Baseline | 40/40 (100.0%) | 20/20 run (Wilson 95% 83.9–100.0%) | 62.0 (60.0–64.8) | 67.0 (65.4–69.9) | 67.4 | 37.5 | 24.2 |
| 2 | SBI mTLS permissive | 40/40 (100.0%) | 20/20 run (Wilson 95% 83.9–100.0%) | 169.0 (167.2–172.8) | 181.2 (178.7–185.6) | 182.2 | 109.0 | 59.8 |
| 4 | Baseline | 80/80 (100.0%) | 20/20 run (Wilson 95% 83.9–100.0%) | 64.2 (60.8–68.2) | 74.8 (70.2–89.0) | 75.4 | 39.0 | 23.2 |
| 4 | SBI mTLS permissive | 80/80 (100.0%) | 20/20 run (Wilson 95% 83.9–100.0%) | 167.5 (160.0–173.2) | 190.6 (179.8–234.9) | 193.7 | 108.8 | 52.0 |
| 8 | Baseline | 160/160 (100.0%) | 20/20 run (Wilson 95% 83.9–100.0%) | 96.2 (88.0–100.2) | 160.5 (111.7–197.4) | 182.4 | 65.5 | 30.0 |
| 8 | SBI mTLS permissive | 160/160 (100.0%) | 20/20 run (Wilson 95% 83.9–100.0%) | 182.0 (178.2–185.8) | 211.1 (200.5–267.0) | 217.3 | 129.2 | 47.5 |
| 16 | Baseline | 320/320 (100.0%) | 20/20 run (Wilson 95% 83.9–100.0%) | 146.2 (124.8–158.5) | 160.8 (150.9–175.4) | 161.3 | 101.8 | 43.0 |
| 16 | SBI mTLS permissive | 320/320 (100.0%) | 20/20 run (Wilson 95% 83.9–100.0%) | 229.2 (211.0–236.0) | 255.2 (242.8–264.5) | 260.3 | 167.5 | 57.2 |
| 32 | Baseline | 640/640 (100.0%) | 20/20 run (Wilson 95% 83.9–100.0%) | 200.8 (188.8–220.5) | 241.7 (227.2–265.4) | 249.1 | 159.0 | 51.8 |
| 32 | SBI mTLS permissive | 640/640 (100.0%) | 20/20 run (Wilson 95% 83.9–100.0%) | 229.0 (217.0–252.2) | 279.0 (253.9–293.2) | 286.5 | 173.0 | 60.8 |

Perbandingan overhead total attach berdasarkan median statistik per-run:

| UE | Baseline median ms | mTLS median ms | Selisih ms (95% CI) | Overhead relatif |
|---:|---:|---:|---:|---:|
| 1 | 242.0 | 301.5 | 59.5 (57.5–61.5) | 24.6% (23.6–25.5%) |
| 2 | 62.0 | 169.0 | 107.0 (103.5–111.2) | 172.6% (159.7–182.6%) |
| 4 | 64.2 | 167.5 | 103.2 (95.0–110.8) | 160.7% (143.3–179.3%) |
| 8 | 96.2 | 182.0 | 85.8 (80.0–94.8) | 89.1% (80.3–107.7%) |
| 16 | 146.2 | 229.2 | 83.0 (62.5–106.5) | 56.8% (40.6–85.1%) |
| 32 | 200.8 | 229.0 | 28.2 (3.0–58.0) | 14.1% (1.4–30.4%) |

## CPU dan RAM per komponen

Angka adalah jumlah mCPU dan MiB dari container dalam kategori pada satu pengambilan `kubectl top` setelah run, lalu diringkas antar-run. Ini snapshot pasca-run, bukan puncak CPU/RAM selama attach. CI adalah bootstrap atas 20 snapshot run.

| UE | Kondisi | NF app CPU mCPU | Istio proxy CPU mCPU | NF app RAM MiB | Istio proxy RAM MiB | Mongo CPU/RAM | UPF CPU/RAM | WebUI CPU/RAM |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | Baseline | 16.2 (15.1–17.2) | 0.0 (0.0–0.0) | 91.8 (91.3–92.4) | 0.0 (0.0–0.0) | 183.6/99.7 | 1.0/19.0 | 1.0/99.2 |
| 1 | SBI mTLS permissive | 16.2 (15.1–17.3) | 49.5 (47.1–51.3) | 92.7 (92.2–93.2) | 325.1 (321.8–328.2) | 192.8/115.3 | 1.0/25.0 | 1.0/98.5 |
| 2 | Baseline | 21.1 (18.4–23.6) | 0.0 (0.0–0.0) | 98.8 (98.2–99.6) | 0.0 (0.0–0.0) | 187.7/165.9 | 1.0/19.2 | 1.1/98.8 |
| 2 | SBI mTLS permissive | 24.8 (22.8–26.6) | 63.1 (59.3–66.5) | 99.2 (98.5–100.0) | 294.5 (291.1–298.0) | 185.6/103.2 | 1.0/25.0 | 1.0/98.7 |
| 4 | Baseline | 36.0 (34.2–37.2) | 0.0 (0.0–0.0) | 112.7 (110.7–114.7) | 0.0 (0.0–0.0) | 185.4/95.7 | 1.0/20.0 | 1.0/99.2 |
| 4 | SBI mTLS permissive | 33.6 (28.2–38.4) | 75.2 (66.0–83.3) | 112.2 (110.0–114.4) | 284.6 (284.4–284.8) | 177.3/136.2 | 1.0/25.8 | 1.0/98.9 |
| 8 | Baseline | 55.1 (48.5–61.7) | 0.0 (0.0–0.0) | 137.7 (134.0–141.4) | 0.0 (0.0–0.0) | 186.1/113.5 | 1.1/21.1 | 1.0/99.0 |
| 8 | SBI mTLS permissive | 55.8 (47.9–62.4) | 111.1 (97.2–122.8) | 137.1 (133.2–141.0) | 285.1 (284.8–285.4) | 198.8/138.3 | 1.8/26.6 | 1.0/98.7 |
| 16 | Baseline | 103.4 (95.8–110.0) | 0.0 (0.0–0.0) | 183.2 (177.2–189.2) | 0.0 (0.0–0.0) | 174.2/73.7 | 2.4/23.1 | 1.0/98.5 |
| 16 | SBI mTLS permissive | 91.5 (77.7–103.6) | 162.8 (139.3–183.2) | 182.6 (176.8–188.3) | 290.2 (289.8–290.6) | 207.2/126.2 | 2.1/28.6 | 1.0/98.5 |
| 32 | Baseline | 211.1 (184.8–231.1) | 0.0 (0.0–0.0) | 169.4 (155.6–182.9) | 0.0 (0.0–0.0) | 206.1/247.5 | 3.1/33.1 | 1.0/91.2 |
| 32 | SBI mTLS permissive | 170.0 (143.1–189.2) | 262.4 (223.1–292.4) | 156.8 (141.2–171.4) | 335.6 (332.4–338.7) | 141.6/194.2 | 2.6/39.0 | 1.0/91.3 |

## Pola kuantitatif

- Korelasi peringkat Spearman eksploratif antara beban dan median latency run-level pada baseline, dibatasi pada sesi yang sama (1–16 UE, n=5): ρ=0.000. Nilai kecil ini konsisten dengan pola latency yang tidak monoton; tidak digunakan sebagai model prediksi atau bukti sebab-akibat.
- Korelasi peringkat Spearman eksploratif antara beban dan median latency run-level pada mTLS, dibatasi pada sesi yang sama (1–16 UE, n=5): ρ=-0.100. Nilai kecil ini konsisten dengan pola latency yang tidak monoton; tidak digunakan sebagai model prediksi atau bukti sebab-akibat.
- sidecar CPU pada kondisi mTLS berubah dari 49.50 pada 1 UE menjadi 262.40 pada 32 UE (5.30×; 430.1%) berdasarkan jumlah container per-run.
- sidecar RAM pada kondisi mTLS berubah dari 325.15 pada 1 UE menjadi 335.55 pada 32 UE (1.03×; 3.2%) berdasarkan jumlah container per-run.
- NF app CPU pada kondisi mTLS berubah dari 16.25 pada 1 UE menjadi 170.00 pada 32 UE (10.46×; 946.2%) berdasarkan jumlah container per-run.
- NF app RAM pada kondisi mTLS berubah dari 92.70 pada 1 UE menjadi 156.80 pada 32 UE (1.69×; 69.1%) berdasarkan jumlah container per-run.

Dampak latency dinilai dari selisih mTLS minus baseline pada setiap tingkat UE beserta CI bootstrap, bukan dengan menganggap tren harus linear. Titik kegagalan attach belum teramati sampai 32 UE jika dilihat dari run yang diuji. Karena keberhasilan semua run tidak bervariasi, bootstrap success-rate menghasilkan CI degenerat 100%; hasil ini adalah observasi 20/20 run per kondisi/beban dan tidak membuktikan probabilitas kegagalan populasi nol.

## Audit cakupan mTLS dan batas interpretasi

Coverage yang tersimpan adalah hitungan agregat yang dihasilkan parser regex Envoy pada saat eksperimen. Raw log Envoy tidak diarsipkan, sehingga klasifikasi setiap baris, deduplikasi request, dan perbandingan ulang parser tidak dapat dilakukan sekarang. Hitungan juga mencakup request yang terjadi sepanjang jendela observasi `--since-time`, sehingga dapat memuat request SBI berulang dan aktivitas latar belakang; angka tersebut bukan persentase dari hanya request attach UE.

| UE | mTLS-classified | Passthrough-classified | Coverage tercatat | Audit |
|---:|---:|---:|---:|---|
| 1 | 969 | 760 | 56.044% | load_sweep_point; raw log tidak tersedia |
| 8 | 6293 | 6080 | 50.8607% | load_sweep_point; raw log tidak tersedia |
| 16 | 12599 | 11100 | 53.1626% | load_sweep_point; raw log tidak tersedia |
| 32 | 26189 | 12179 | 68.2574% | load_sweep_point; raw log tidak tersedia |
| not_attributable | 898 | 356 | 71.6% | prior_all_logs_aggregate; raw log tidak tersedia |

Ringkasan agregat terdahulu sebesar 71,6% (898 mTLS-classified dari 1.254 request teridentifikasi) berasal dari kumpulan log yang lebih luas dan tidak memiliki jumlah UE yang dapat diatribusikan. Angka ini tidak sebanding langsung dengan titik load sweep 1/8/16/32 UE. Untuk seluruh angka coverage, raw log Envoy tidak tersedia untuk audit ulang, dan jendela hitung dapat memuat trafik selain attach; karena itu tidak ditafsirkan sebagai perubahan coverage akibat beban. Gunakan frasa **‘SBI service-mesh dengan konfigurasi mTLS permissive dan cakupan terukur oleh parser’**. Jangan menyebutnya mTLS penuh. Sebagian request diklasifikasikan Passthrough, yang konsisten dengan keterbatasan service discovery Open5GS yang memakai IP pod.

## Grafik

![Median latency attach](load_sweep_figures/latency_median.svg)

![Tail latency p95](load_sweep_figures/latency_p95.svg)

![Latensi prosedural](load_sweep_figures/latency_procedures.svg)

![CPU aplikasi NF dan sidecar](load_sweep_figures/resource_cpu.svg)

![RAM aplikasi NF dan sidecar](load_sweep_figures/resource_ram.svg)

![Attach success rate](load_sweep_figures/success_rate.svg)

## Kesimpulan untuk rumusan masalah

Pada 1–32 UE dalam eksperimen on-prem ini, attach sukses pada seluruh 20 run per kondisi dan tingkat beban. Median dan tail latency mTLS dapat dibandingkan terhadap baseline pada unit run; besar overhead dan intervalnya tersedia di tabel efek. CPU/RAM dicatat sebagai snapshot per run dan telah dipisahkan antara 10 aplikasi NF, 10 sidecar Envoy, MongoDB, UPF, dan WebUI. Data mendukung penilaian empiris tentang latency serta kebutuhan resource dalam kondisi uji. Cakupan keamanan hanya dapat dilaporkan sebagai estimasi parser agregat karena raw Envoy log tidak disimpan; validasi coverage yang dapat direproduksi memerlukan pengukuran ulang dengan arsip log mentah.

## Artefak yang dapat direproduksi

- `results/load_sweep_run_level_analysis.csv`: satu baris per run, statistik latensi per run dan resource terpisah per kategori.
- `results/load_sweep_run_level_summary_ci.csv`: estimasi dan CI 95% bootstrap per kondisi/beban.
- `results/load_sweep_condition_effects_ci.csv`: selisih mTLS-baseline dan overhead relatif per tingkat beban.
- `results/load_sweep_coverage_audit.csv`: hitungan coverage historis dengan status audit.
- `results/load_sweep_figures/*.svg`: grafik vektor.
- Analisis dibuat oleh `scripts/analyze_load_sweep.py` memakai Python standard library.
