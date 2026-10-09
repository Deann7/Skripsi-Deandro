# Hasil mitigasi variasi latency — variance_mitigation_20261007_retry_1018

Kampanye selesai: 30 run, 60 attach UE berhasil (100%). 5 run pada tiap kombinasi kondisi keamanan dan perlakuan host. Hasil ini merupakan pilot deskriptif; keberhasilan eksekusi tidak berarti variasi pasti berkurang.

## 1. Tujuan

Menilai perubahan latency ketika service latar dihentikan dan kebijakan frekuensi CPU diubah pada kernel yang sama. Beban tetap 2 UE; setiap run merekreasi hanya pod UE. Konfigurasi keamanan tetap baseline tanpa sidecar dan SBI mTLS PERMISSIVE.

## 2. Kondisi awal dan checkpoint

Host Ubuntu 22.04.5, kernel 6.8.0-138-generic, Ryzen 5 5625U (6 core/12 thread), RAM 15 GiB; host bare-metal dual-boot. Governor awal: powersave. Checkpoint logis SQLite/config K3s root-only tersedia di /var/backups/k3s-variance-20261007-095644; ini bukan snapshot VM atau backup penuh PVC.

## 3. Service dan pemulihan cluster

Service/timer yang sempat dihentikan: apt-daily.timer, apt-daily-upgrade.timer, unattended-upgrades.service, packagekit.service. Pengindeks file `tracker-miner-fs-3.service` dihentikan sementara. Transaksi apt/dpkg dan PackageKit diperiksa sebelum penghentian. Service dan governor dipulihkan otomatis, tidak ada kesalahan pemulihan.

Akar gangguan preflight: host Wi-Fi memakai 10.11.227.7, tetapi node/API K3s masih mengiklankan 192.168.1.30 yang tidak terpasang di host. Penambahan alias /32 pada lo memulihkan DNS serta akses API/kubelet. NF diperbarui secara berurutan untuk memperbarui sertifikat sidecar/alamat NF yang lama. Alias lokal dipertahankan agar cluster tetap berfungsi; helper memastikan alamat ini sebelum kampanye berikutnya. K3s/kernel/Wi-Fi tidak dihentikan.

## 4. Pengendalian CPU dan IRQ

Tahap CPU menggunakan governor performance setelah penghentian service. Affinity/isolasi CPU dan IRQ tidak disetel secara manual agar penempatan resource workload Kubernetes tetap sama; distribusi interrupt, softirq, affinity proses, dan frekuensi dicatat. Uji ini menguji kebijakan frekuensi CPU, bukan membuktikan pengaruh CPU isolation atau IRQ affinity.

Daemon irqbalance tetap aktif. Snapshot IRQ menunjukkan IRQ 66 (NVMe nvme0q0) berpindah dari CPU 8 ke CPU 5 antara pemeriksaan; perubahan ini tidak dilakukan melalui script treatment. Karena tidak ada trace affinity per saat, waktu perpindahannya belum diketahui dan dampak IRQ belum diisolasi. Bukti ada di artifacts/irq_affinity_before.json, irq_affinity_after.json, dan irqbalance_state.txt.

## 5. Preflight

Dua UE berhasil Registration dan PDU Session sebelum kampanye. Metrik pod tersedia, gNB–AMF/SCTP tersambung. Status Ready/restart NF dibandingkan sebelum/sesudah setiap run. Setiap UE baru memiliki restartCount=0 pada run terukur. Restart sebelum warm-up untuk pemulihan/konfigurasi tidak dihitung sebagai run. Attach akhir setelah pemulihan host: 2/2. Verifikasi tambahan pada `artifacts/final_validation.txt` menunjukkan seluruh pod aktif Ready, Metrics API berfungsi, service kembali aktif, dan governor kembali `powersave` pada seluruh CPU. Tujuh regression test lulus (`artifacts/final_regression_tests.txt`).

Warm-up baseline awal dikecualikan karena gNB sempat tersambung ke AMF lama yang masih terminasi, lalu asosiasi SCTP hilang setelah pod tersebut berhenti. Setelah endpoint AMF stabil, gNB dipulihkan sebelum run terukur. Project sekarang menunggu pod AMF lama benar-benar hilang dan endpoint NGAP stabil sebelum memulai asosiasi gNB, serta mengabaikan pod UE yang sedang terminasi saat memilih UE baru. Ini memperbaiki kesiapan pengujian, bukan membuktikan penyebab spike PDU historis.

## 6. Hasil 2 UE

Unit analisis utama adalah run: median dua UE dihitung per run; tabel menampilkan median, nearest-rank p95, dan sample SD dari lima median per run. Dengan n=5, p95 antarrun adalah nilai maksimum sampel. P95 dalam-run (interpolasi linear) ada di run_level.csv.

| Perlakuan | Kondisi | Metrik | Median (ms) | p95 (ms) | SD (ms) |
|---|---|---|---:|---:|---:|
| Awal | baseline_no_mtls | registration_latency_ms | 39.00 | 41.50 | 6.73 |
| Awal | baseline_no_mtls | pdu_latency_ms | 26.00 | 217.00 | 85.87 |
| Awal | baseline_no_mtls | total_attach_latency_ms | 65.00 | 241.50 | 79.62 |
| Awal | sbi_mtls_permissive | registration_latency_ms | 84.00 | 92.00 | 5.57 |
| Awal | sbi_mtls_permissive | pdu_latency_ms | 47.50 | 48.00 | 2.04 |
| Awal | sbi_mtls_permissive | total_attach_latency_ms | 132.00 | 140.00 | 6.57 |
| Service dihentikan | baseline_no_mtls | registration_latency_ms | 38.00 | 42.50 | 2.38 |
| Service dihentikan | baseline_no_mtls | pdu_latency_ms | 24.00 | 25.50 | 0.94 |
| Service dihentikan | baseline_no_mtls | total_attach_latency_ms | 62.00 | 68.00 | 3.29 |
| Service dihentikan | sbi_mtls_permissive | registration_latency_ms | 84.50 | 90.50 | 4.48 |
| Service dihentikan | sbi_mtls_permissive | pdu_latency_ms | 45.00 | 50.50 | 2.82 |
| Service dihentikan | sbi_mtls_permissive | total_attach_latency_ms | 130.50 | 138.00 | 6.40 |
| Service + CPU performance | baseline_no_mtls | registration_latency_ms | 27.50 | 30.00 | 1.32 |
| Service + CPU performance | baseline_no_mtls | pdu_latency_ms | 18.00 | 19.00 | 0.84 |
| Service + CPU performance | baseline_no_mtls | total_attach_latency_ms | 46.50 | 49.00 | 1.99 |
| Service + CPU performance | sbi_mtls_permissive | registration_latency_ms | 85.00 | 98.00 | 8.16 |
| Service + CPU performance | sbi_mtls_permissive | pdu_latency_ms | 47.00 | 49.50 | 2.10 |
| Service + CPU performance | sbi_mtls_permissive | total_attach_latency_ms | 132.00 | 146.50 | 10.07 |


Resource berikut adalah median dari rata-rata per run. CPU/RAM NF dan sidecar berasal dari Metrics Server; CPU/RAM UE berasal dari CRI.

| Perlakuan | Kondisi | CPU NF (mCPU) | RAM NF (MiB) | CPU proxy (mCPU) | RAM proxy (MiB) | CPU UE (mCPU) | RAM UE (MiB) |
|---|---|---:|---:|---:|---:|---:|---:|
| Awal | baseline_no_mtls | 19.00 | 91.00 | N/A | N/A | 2.91 | 2.97 |
| Awal | sbi_mtls_permissive | 12.25 | 90.25 | 36.75 | 333.25 | 2.48 | 2.98 |
| Service | baseline_no_mtls | 15.00 | 94.00 | N/A | N/A | 2.75 | 2.98 |
| Service | sbi_mtls_permissive | 14.50 | 93.00 | 52.50 | 343.00 | 2.36 | 2.98 |
| Service + performance | baseline_no_mtls | 13.73 | 98.25 | N/A | N/A | 2.22 | 2.97 |
| Service + performance | sbi_mtls_permissive | 13.00 | 96.00 | 30.00 | 316.00 | 7.22 | 2.94 |

MongoDB dan UPF dipisahkan dalam `resource_by_run.csv`. CPU UE dihitung dari interval counter yang tersedia, bukan dari waktu pesan PDU saja.

## 7. Perbandingan sebelum/sesudah dan historis

Data historis 20 run dibandingkan memakai definisi statistik yang sama di historical_comparison.csv. Karena sesi/waktu serta jumlah run berbeda, selisih terhadap data lama tidak membuktikan efek kausal mitigasi. Bukti perubahan pada sesi sekarang ada di effects.csv; overhead mTLS per perlakuan ada di overhead.csv.

## 8. Spike PDU

PDU >=200 ms ditemukan pada 2 attach UE. Daftar per UE/run ada di spikes_pdu_ge200ms.csv; sampel CPU/PSI pada interval PDU ada di spike_host_windows.csv.

- Awal: 2 spike UE.
- Service dihentikan: 0 spike UE.
- Service + CPU performance: 0 spike UE.

Pencocokan log mengukur selang UE mengirim Registration Complete sampai AMF mencatat Registration complete; hasil per UE ada di registration_complete_path.csv. Jeda yang berada sebelum AMF memproses Registration Complete dapat masuk ke metrik PDU berbasis timestamp UE. RRC start spread dan no-SI per run ada di startup_timing_by_run.csv; dua UE pada satu run tidak selalu memulai RRC pada waktu yang sama.

## 9. Interpretasi

- Spike 01_original/baseline_no_mtls/run 3/IMSI 999700000000001: PDU 215.0 ms; UE RegComplete→log AMF 200.514 ms; AMF Complete→UE PDU sukses 14.84 ms; selisih awal RRC dua UE 2500.0 ms.
- Spike 01_original/baseline_no_mtls/run 3/IMSI 999700000000002: PDU 219.0 ms; UE RegComplete→log AMF 205.176 ms; AMF Complete→UE PDU sukses 13.372 ms; selisih awal RRC dua UE 2500.0 ms.
- baseline_no_mtls, Service dihentikan terhadap Awal: median -4.615%, p95 -71.843%, SD -95.873% (angka negatif berarti turun).
- baseline_no_mtls, Service + CPU performance terhadap Service dihentikan: median -25.0%, p95 -27.941%, SD -39.523% (angka negatif berarti turun).
- sbi_mtls_permissive, Service dihentikan terhadap Awal: median -1.136%, p95 -1.429%, SD -2.641% (angka negatif berarti turun).
- sbi_mtls_permissive, Service + CPU performance terhadap Service dihentikan: median 1.149%, p95 6.159%, SD 57.485% (angka negatif berarti turun).

Penghentian service dan performance governor telah diuji, tetapi sumber spike belum dapat dipastikan dari pilot ini. CPU host yang rendah pada satu sampel tidak meniadakan jeda scheduling singkat, dan IRQ count bukan ukuran latency IRQ. Trace host 100 ms serta CRI 500 ms bersifat pendukung; tidak cukup untuk memastikan penyebab di jalur UE–gNB–AMF/SMF/UPF.

Cakupan keamanan dihitung ulang pada outbound request HTTP SBI port 7777 yang menerima respons tanpa flag kegagalan transport, memakai satu parser untuk semua perlakuan. Route mTLS diverifikasi terhadap konfigurasi TLS dan metadata endpoint dari Envoy; plaintext memakai PassthroughCluster. Kegagalan transport/unknown disimpan terpisah (HTTP 4xx/5xx tanpa kegagalan transport tetap dapat memakai TLS), retry dan background traffic tetap tercakup. Verifikasi memakai konfigurasi client-certificate SDS, CA-validation SDS, metadata endpoint, dan respons tanpa kegagalan transport; belum menggunakan packet capture pada kejadian spike. Definisi ini berbeda dari coverage lama berbasis hitungan semua nama cluster, sehingga persentase lama tidak boleh langsung dibandingkan.

| Perlakuan | mTLS terverifikasi konfigurasi | Plaintext | Unknown | Gagal | Cakupan (%) |
|---|---:|---:|---:|---:|---:|
| Awal | 481 | 380 | 0 | 0 | 55.865 |
| Service dihentikan | 457 | 380 | 0 | 0 | 54.6 |
| Service + CPU performance | 457 | 380 | 0 | 0 | 54.6 |


Observasi frekuensi host (median dari rata-rata per run, rata-rata seluruh logical CPU):

| Perlakuan | Kondisi | Frekuensi (MHz) | CPU host sibuk (%) |
|---|---|---:|---:|
| Awal | baseline_no_mtls | 2593.8 | 27.4 |
| Awal | sbi_mtls_permissive | 3566.7 | 21.9 |
| Service | baseline_no_mtls | 2577.3 | 25.6 |
| Service | sbi_mtls_permissive | 3636.3 | 20.9 |
| Service + performance | baseline_no_mtls | 3378.2 | 18.4 |
| Service + performance | sbi_mtls_permissive | 3584.4 | 22.1 |

Pada baseline, tambahan governor performance terhadap kondisi service-paused menaikkan frekuensi host teramati sekitar 31% dan menurunkan median latency 25%. Pada mTLS, frekuensi sudah sekitar 3,6 GHz sebelum perubahan; frekuensi dan median latency tidak naik/turun dengan pola yang sama. Ini selaras dengan respons yang bergantung pada workload, tetapi frekuensi rata-rata seluruh CPU bukan frekuensi core NF tertentu dan urutan perlakuan tidak diacak.

Tidak ditemukannya spike setelah perlakuan hanya berlaku pada sampel lima run; belum membuktikan spike hilang permanen. Dalam run baseline 3, kedua UE mengalami PDU tinggi pada waktu yang berbeda: awal RRC terpisah 2,5 detik karena satu UE mengalami no-SI saat cell selection. Jeda sebelum RRC tersebut tidak masuk definisi total attach (RRC pertama sampai PDU berhasil). Pernyataan “dua UE spike dalam run yang sama” tidak otomatis berarti spike simultan.

Selang RegComplete UE→log AMF pada kedua spike adalah 200,514 dan 205,176 ms, sedangkan AMF Complete→PDU UE sukses hanya 14,840 dan 13,372 ms. Temuan melokalisasi sebagian besar waktu tambahan ke sebelum AMF mencatat Registration Complete; jalur tersebut masih mencakup UE, gNB, jaringan, serta scheduling AMF.

Parameter SCTP dibaca tanpa diubah: sack_timeout=200 ms, rto_min=1000 ms (`artifacts/sctp_parameters_readonly.txt`). [Dokumentasi kernel Linux](https://docs.kernel.org/networking/ip-sysctl.html) menjelaskan sack_timeout sebagai batas tunggu pengiriman SACK, dengan default 200 ms. Kecocokan angka ini membentuk hipotesis delayed-SACK/transport; belum membuktikan timer tersebut menyebabkan spike, karena tidak ada packet capture pada spike baru.

## 10. Keterbatasan dan langkah berikutnya

Lima run per kombinasi cukup untuk pilot yang diminta, tetapi estimasi tail dan SD belum presisi. Urutan host treatment tetap (awal, service, performance) sehingga waktu, suhu, dan cache bisa memengaruhi perbandingan. Metrics Server mengukur CPU NF/sidecar dengan jendela scrape tersendiri dan dapat menampilkan nilai cache; tidak dipakai sebagai bukti CPU spike milidetik. Resource UE memakai counter CRI yang ditautkan dengan nama pod setiap run; CPU dihitung sebagai 1000 × delta CPU core-nanoseconds / delta timestamp-nanoseconds. Jendela observasi berakhir pada snapshot resource setelah log attach dikumpulkan. Sampel pertama yang belum lengkap dikecualikan; tidak diganti dengan nol.

Kesimpulan harus mengikuti angka, termasuk apabila SD/p95 meningkat atau spike masih ada. Jangan menyebut SBI PERMISSIVE sebagai mTLS penuh. Tidak ada pengujian PREEMPT_RT, AKS, atau perubahan jumlah UE pada kampanye ini. Data lama tidak ditimpa. Tidak perlu menambah pengulangan tanpa batas; eksperimen affinity atau kernel hanya diperlukan bila menjadi pertanyaan penelitian baru.

Dasar umum: [isolasi CPU Linux](https://docs.kernel.org/admin-guide/cpu-isolation.html) menjelaskan kebutuhan housekeeping dan trade-off; [CPUFreq](https://docs.kernel.org/admin-guide/pm/cpufreq.html) menjelaskan kebijakan frekuensi; [PREEMPT_RT](https://docs.kernel.org/core-api/real-time/theory.html) mengurangi latency penjadwalan tetapi tidak menjamin semua latency end-to-end hilang; [Google Benchmark](https://github.com/google/benchmark/blob/main/docs/user_guide.md) membahas warm-up dan statistik pengulangan.

## Artefak dan pemulihan

- CSV ringkas untuk dibaca terlebih dahulu: [hasil_utama.csv](../results/variance_mitigation_20261007_retry_1018/hasil_utama.csv).
- CSV pendukung: comparison.csv, effects.csv, run_level.csv, resource_by_run.csv, ue_cri_resource_by_run.csv, overhead.csv, historical_comparison.csv.
- Trace waktu dan host: registration_complete_path.csv, startup_timing_by_run.csv, host_by_run.csv.
- Spike dan coverage: spikes_pdu_ge200ms.csv, spike_host_windows.csv, coverage_route_counts.csv, coverage_classified_requests.csv.
- Raw/log per perlakuan di 01_original/, 02_services_paused/, 03_services_paused_performance/.
- State dan bukti pemulihan di treatment_state.json dan artifacts/restored_host.txt.

Jika pemulihan manual diperlukan: `sudo python3 scripts/restore_variance_host.py results/variance_mitigation_20261007_retry_1018/treatment_state.json`. Alias lokal hanya dilepas setelah alamat node tersedia pada interface lain; melepasnya saat IP Wi-Fi berbeda akan memutus akses internal cluster lagi.
