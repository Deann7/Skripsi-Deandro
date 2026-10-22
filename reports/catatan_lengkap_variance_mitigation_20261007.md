# Catatan lengkap pengujian dan penelusuran variasi latency 5G Core

Tanggal dokumentasi: 7 Oktober 2026. Catatan ini merangkum pekerjaan yang sudah dilakukan berdasarkan laporan, CSV, log, dan artefak kampanye `variance_mitigation_20261007_retry_1018`. Penulisan catatan ini tidak menjalankan eksperimen baru dan tidak mengubah data lama.

## 1. Pertanyaan dosen dan jawaban yang sudah diperoleh

Pertanyaan yang ditindaklanjuti adalah apakah variasi latency dapat dikurangi melalui pengendalian proses latar belakang dan CPU pada kernel standar, serta apakah lokasi keterlambatan dapat ditelusuri.

**Pengujian berhasil dijalankan, tetapi penyebab pasti spike belum berhasil dibuktikan.** Pengendalian host menunjukkan perbaikan pada baseline dalam sampel pengujian ini. Pada mTLS, perbaikan tidak konsisten. Pencocokan log berhasil mempersempit lokasi dua spike sekitar 200 ms ke selang antara UE mengirim Registration Complete dan AMF mencatat pesan tersebut.

Keberhasilan operasional, perbaikan latency, dan pembuktian penyebab adalah tiga hasil yang berbeda:

| Aspek | Hasil saat ini |
|---|---|
| Eksperimen dapat dijalankan sampai selesai | Ya: 30 run terukur, 60/60 attach berhasil |
| Baseline lebih stabil setelah pengendalian host | Teramati dalam pilot ini |
| mTLS lebih stabil setelah pengendalian host | Belum konsisten |
| Lokasi waktu tambahan pada dua spike dapat dipersempit | Ya, sebelum AMF mencatat Registration Complete |
| Service tertentu terbukti menyebabkan spike | Belum |
| SCTP atau scheduling terbukti menjadi penyebab | Belum |
| Spike terbukti hilang permanen | Belum |

## 2. Lingkungan dan batas pekerjaan

- Host fisik dual-boot, bukan VM.
- Ubuntu 22.04.5; kernel `6.8.0-138-generic`.
- AMD Ryzen 5 5625U: 6 core fisik, 12 CPU logis; RAM sekitar 15 GiB.
- Kubernetes K3s, Open5GS, dan UERANSIM pada on-premises.
- Governor awal `powersave`.
- Kondisi keamanan: baseline tanpa sidecar/mTLS dan SBI service-mesh dengan mTLS **PERMISSIVE**.
- Beban pilot tetap 2 UE; AKS tidak diuji dan kernel tidak diganti.
- Data load sweep historis tetap dipertahankan. Pilot ini tidak menggantikan kampanye load sweep utama.

Snapshot VM tidak dibuat karena lingkungan sebenarnya bukan VM. Sebagai langkah pengamanan, dibuat **checkpoint logis SQLite dan konfigurasi K3s** di `/var/backups/k3s-variance-20261007-095644/`, dengan akses root-only. Pemeriksaan SQLite `quick_check` menghasilkan `ok`. Checkpoint ini bukan cadangan penuh OS atau seluruh volume/PVC; keterbatasan ini tetap berlaku.

## 3. Pemeriksaan awal dan pemulihan kesiapan sistem

Kondisi OS/kernel, CPU/governor, RAM, service, proses, resource host, jaringan, serta status Kubernetes dicatat sebelum treatment. Ditemukan gangguan cluster yang perlu diperbaiki agar hasil eksperimen tidak tercampur kegagalan infrastruktur.

### 3.1 Alamat node K3s tidak tersedia pada host

Wi-Fi host menggunakan `10.11.227.7`, sementara node/API K3s masih mengiklankan `192.168.1.30`. Alamat yang diiklankan tersebut tidak terpasang pada host. Kondisi ini mengganggu akses internal API/kubelet, CoreDNS, dan Metrics API.

Perbaikan yang dilakukan adalah menambahkan alias lokal `192.168.1.30/32` pada interface `lo`. Setelah itu konektivitas internal cluster pulih. K3s dan koneksi Wi-Fi tidak dihentikan.

**Alias ini tetap dipertahankan agar cluster berfungsi.** Ini merupakan perbaikan infrastruktur, bukan treatment pengurangan noise. Alias bersifat sementara dan hilang setelah reboot; helper project dapat memeriksa dan menerapkannya kembali pada lingkungan lokal yang sesuai. Jangan melepasnya selama alamat node belum tersedia melalui interface lain.

### 3.2 Pemulihan NF dan sidecar

Pod PCF/UDR/UE yang bermasalah dipulihkan. Workload NF diperbarui secara berurutan dengan konfigurasi keamanan yang sama untuk memperbarui sertifikat sidecar dan metadata layanan yang sudah lama. Pemulihan ini dilakukan sebelum pengukuran yang diterima sebagai run eksperimen.

### 3.3 Race antara gNB baru dan AMF yang sedang dihentikan

Pada warm-up baseline, gNB baru sempat membentuk asosiasi SCTP dengan AMF lama yang masih dalam proses terminasi. Ketika AMF lama selesai dihentikan, asosiasi SCTP gNB ikut terputus. Log menunjukkan NG Setup sekitar `03:34:33 UTC` dan putusnya asosiasi sekitar `03:34:59 UTC`.

Warm-up yang gagal dikecualikan; belum ada run terukur pada saat itu. Setelah endpoint AMF stabil, gNB dibuat ulang dan attach berhasil.

Project diperbaiki agar menunggu satu pod AMF Ready, tidak ada AMF lama yang sedang terminasi, dan endpoint NGAP hanya mengarah ke AMF aktif sebelum gNB dibuat ulang. Pemilihan pod UE juga mengabaikan pod yang sedang terminasi.

**Temuan race ini menjelaskan kegagalan preflight tersebut, bukan bukti penyebab spike PDU 200 ms pada run terukur.** Kode pengerasan project ditambahkan setelah driver kampanye sudah dimuat; koreksi warm-up selama kampanye dicatat terpisah dalam artefak eksekusi.

## 4. Treatment host yang benar-benar diuji

| Tahap | Service non-esensial | Governor |
|---|---|---|
| Kondisi awal | Mengikuti kondisi awal host | powersave |
| Service dihentikan | Dihentikan sementara | powersave |
| Service + performance | Tetap dihentikan sementara | performance |

Unit yang dihentikan sementara:

- `apt-daily.timer`;
- `apt-daily-upgrade.timer`;
- `unattended-upgrades.service`;
- `packagekit.service`;
- user service `tracker-miner-fs-3.service`.

Sebelum penghentian, nama/status unit dicatat dan diperiksa bahwa tidak ada transaksi apt/dpkg maupun transaksi PackageKit aktif. Penghentian bukan dilakukan di tengah instalasi paket.

K3s, container runtime, jaringan, workload 5G Core, GUI/browser, cron, monitoring, dan irqbalance tetap berjalan. Tidak semua aktivitas latar belakang host dieliminasi.

**CPU isolation, CPU affinity, dan IRQ affinity tidak diatur secara manual.** Treatment CPU hanya mengubah governor. Karena irqbalance tetap aktif, penempatan IRQ masih dapat berubah otomatis. Snapshot menunjukkan IRQ 66 NVMe berpindah dari CPU 8 ke CPU 5; waktu dan pengaruhnya terhadap latency belum diketahui.

## 5. Rancangan pengujian dan cara menghitung hasil

Dua kondisi keamanan × tiga treatment host × lima run menghasilkan **30 run**, masing-masing dengan dua UE, sehingga ada **60 percobaan attach**.

Setiap run terukur membuat ulang pod UE, bukan seluruh cluster. Perubahan NF dilakukan pada batas konfigurasi keamanan dan pemulihan preflight. Baseline dijalankan terlebih dahulu; tiga treatment host dilakukan berurutan. Kondisi host kemudian dikembalikan sebelum rangkaian mTLS. Urutan tidak diacak.

Data yang disimpan mencakup timestamp run, latency Registration/PDU/total, log UE dan NF, status/restart pod, event Kubernetes, CPU/RAM container, log Envoy, serta sampel CPU/frekuensi/IRQ/context switch/PSI host.

Analisis utama menggunakan **run sebagai unit sampel**:

1. Hitung median latency kedua UE pada setiap run.
2. Untuk setiap kombinasi kondisi/treatment, hitung median, p95 nearest-rank, dan standar deviasi sampel dari lima median run.
3. Dengan lima run, p95 nearest-rank sama dengan nilai maksimum sampel. Estimasi ini belum merupakan tail latency populasi yang presisi.

P95 dalam-run tersedia terpisah dalam CSV. Dua UE dalam satu run tidak diperlakukan sebagai dua sampel eksperimen independen. CPU/RAM aplikasi NF, sidecar, MongoDB, UPF, dan UE dipisahkan. Metrics Server memiliki jendela scrape sendiri; data tersebut tidak membuktikan penggunaan CPU tepat pada spike milidetik.

## 6. Hasil utama

### 6.1 Total attach latency

| Kondisi | Treatment | Median (ms) | p95 (ms) | SD (ms) |
|---|---|---:|---:|---:|
| Baseline | Awal | 65,0 | 241,5 | 79,63 |
| Baseline | Service dihentikan | 62,0 | 68,0 | 3,29 |
| Baseline | Service + performance | 46,5 | 49,0 | 1,99 |
| mTLS PERMISSIVE | Awal | 132,0 | 140,0 | 6,57 |
| mTLS PERMISSIVE | Service dihentikan | 130,5 | 138,0 | 6,40 |
| mTLS PERMISSIVE | Service + performance | 132,0 | 146,5 | 10,07 |

Setelah penghentian service pada baseline, median turun sekitar 4,6%, p95 turun 71,8%, dan SD turun 95,9%. Penurunan besar p95/SD sangat dipengaruhi tidak munculnya kembali satu run dengan dua spike pada sampel berikutnya. Tambahan governor performance menurunkan median 25% dibanding tahap service-paused.

Pada mTLS, penghentian service mengubah median hanya sekitar −1,1%. Tambahan performance tidak menurunkan median dan SD justru meningkat. Karena itu, tidak tepat menyebut treatment berhasil menghilangkan variasi pada semua konfigurasi.

### 6.2 Pemisahan Registration dan PDU

| Kondisi | Treatment | Median Registration (ms) | Median PDU (ms) | p95 PDU (ms) |
|---|---|---:|---:|---:|
| Baseline | Awal | 39,0 | 26,0 | 217,0 |
| Baseline | Service dihentikan | 38,0 | 24,0 | 25,5 |
| Baseline | Service + performance | 27,5 | 18,0 | 19,0 |
| mTLS | Awal | 84,0 | 47,5 | 48,0 |
| mTLS | Service dihentikan | 84,5 | 45,0 | 50,5 |
| mTLS | Service + performance | 85,0 | 47,0 | 49,5 |

Pada baseline awal, outlier dominan muncul dalam interval pengukuran PDU. Pada mTLS, median Registration dan PDU sama-sama lebih tinggi dibanding baseline. Perbandingan ini mengukur dampak konfigurasi mesh secara keseluruhan; tanpa kontrol sidecar tanpa mTLS, overhead proxy dan overhead kriptografi belum dapat dipisahkan.

### 6.3 Frekuensi CPU yang benar-benar teramati

Frekuensi rata-rata host baseline sekitar 2,58 GHz pada tahap service-paused dan 3,38 GHz pada tahap performance. Kenaikan sekitar 31% ini disertai penurunan median attach 25%.

Pada mTLS, frekuensi teramati sudah sekitar 3,6 GHz sebelum treatment performance dan tetap sekitar angka tersebut sesudahnya. Ini memberi penjelasan yang masuk akal mengapa label governor performance tidak otomatis mempercepat mTLS. Namun, frekuensi merupakan rata-rata seluruh CPU logis, bukan trace core tertentu yang menjalankan NF; ini masih observasi pendukung, bukan pembuktian sebab-akibat.

## 7. Penelusuran dua spike sekitar 200 ms

Kedua spike ditemukan pada **baseline kondisi awal, run 3**, bukan pada mTLS:

| UE | Registration (ms) | PDU (ms) | Total (ms) | UE RegComplete → log AMF (ms) | Log AMF → PDU sukses UE (ms) |
|---|---:|---:|---:|---:|---:|
| IMSI berakhiran 001 | 25 | 215 | 240 | 200,514 | 14,840 |
| IMSI berakhiran 002 | 24 | 219 | 243 | 205,176 | 13,372 |

Alur yang terbaca dari timestamp:

```text
UE mencatat pengiriman Registration Complete
                  |
          sekitar 200–205 ms
                  |
AMF mencatat Registration Complete
                  |
           sekitar 13–15 ms
                  |
UE mencatat keberhasilan PDU Session
```

Maknanya: interval yang diberi nama latency PDU pada pengukuran UE mencakup waktu menunggu yang terjadi sebelum AMF mencatat penyelesaian Registration. Sebagian besar waktu tambahan pada dua kejadian ini berada di selang tersebut. Tidak tepat langsung menganggap seluruh 200 ms sebagai waktu pemrosesan pembuatan PDU session, ataupun sebagai biaya kriptografi mTLS.

Timestamp log bukan bukti waktu transmisi paket di jaringan secara langsung. Selang tersebut masih dapat mencakup penjadwalan UE/gNB, transport, antrean, penjadwalan AMF, atau waktu pencatatan log. Pencocokan log mempersempit lokasi pengamatan, belum menentukan mekanisme fisiknya.

Kedua UE tidak mengalami spike secara simultan: awal RRC terpisah sekitar 2,5 detik karena salah satu UE mengalami cell selection/no-SI. Waktu tunggu sebelum RRC pertama tidak masuk definisi total attach pada kampanye ini. Dengan demikian, dua UE dalam satu run tidak berarti keduanya memulai attach pada saat yang persis sama.

Pada sepuluh run baseline berikutnya tidak ditemukan spike PDU ≥200 ms. Pada 15 run mTLS juga tidak ditemukan spike tersebut. Jumlah sampel ini belum membuktikan spike hilang permanen.

## 8. Hipotesis yang masih terbuka

| Hipotesis | Bukti yang tersedia | Yang belum tersedia |
|---|---|---|
| Aktivitas host memengaruhi variasi | Baseline lebih stabil setelah treatment | Service penyebab spesifik; kontrol urutan/waktu |
| Kebijakan frekuensi CPU memengaruhi baseline | Frekuensi teramati naik dan median turun | Trace frekuensi/scheduling core workload pada spike |
| Mekanisme SCTP berhubungan dengan jeda 200 ms | Parameter `sack_timeout=200 ms` dibaca pada gNB | Packet capture spike yang menunjukkan DATA/SACK dan mekanisme pemicunya |
| Scheduling UE/gNB/AMF menunda pesan | Lokasi jeda masih mencakup proses tersebut | Trace wake-up/runnable/running yang bertepatan dengan spike |
| mTLS merupakan penyebab tunggal spike | Tidak didukung: spike juga muncul tanpa mTLS | Eksperimen terkontrol yang memisahkan proxy dan kriptografi |

Parameter SCTP hanya dibaca, tidak diubah. `rto_min` terbaca 1000 ms. Kesamaan durasi spike dengan `sack_timeout` membentuk hipotesis, tetapi timer tersebut tidak otomatis menjelaskan mengapa pesan menunggu. Hubungan ini perlu dibuktikan dengan urutan paket pada kejadian yang sama.

Sampel host sekitar 100 ms dan CRI sekitar 500 ms terlalu kasar untuk memastikan mekanisme penundaan proses. CPU host yang tidak tinggi tidak menyingkirkan kemungkinan satu thread tertunda atau satu core sibuk.

## 9. Validasi cakupan keamanan

Satu parser dipakai untuk seluruh tahap mTLS. Denominator adalah outbound HTTP SBI port 7777 yang menerima respons tanpa flag kegagalan transport. Retry, request berulang, dan background traffic tetap dihitung; inbound duplikat dan MongoDB dikecualikan.

Route mTLS diperiksa berdasarkan konfigurasi client certificate SDS, validasi CA SDS, metadata endpoint Istio, serta respons request. Snapshot endpoint tambahan diambil setelah kampanye; identitas pod NF tetap stabil selama tahap mTLS. Ini merupakan validasi konfigurasi dan respons, bukan bukti packet capture TLS untuk setiap request.

| Treatment | Request mTLS tervalidasi konfigurasi | Plaintext | Cakupan |
|---|---:|---:|---:|
| Awal | 481 | 380 | 55,865% |
| Service dihentikan | 457 | 380 | 54,600% |
| Service + performance | 457 | 380 | 54,600% |

Unknown dan kegagalan transport bernilai nol pada hitungan tersebut. PERMISSIVE dan keberadaan plaintext berarti sistem tidak disebut mTLS penuh. Persentase ini tidak langsung dibandingkan dengan angka lama 71,6% karena definisi/parser/jendela pengukuran berbeda.

## 10. Perbaikan project dan verifikasi

Perbaikan meliputi pemeriksaan alamat node lokal, penantian endpoint AMF yang stabil, pemilihan UE yang tidak sedang terminasi, runner treatment dengan pemulihan otomatis, sampler CRI, analisis offline, dan dokumentasi penggunaan.

Analisis juga diperbaiki untuk membaca timestamp RFC3339 dengan pecahan nanodetik pada Python 3.10, menghitung CPU UE dari selisih counter yang valid, dan menolak mengklasifikasikan TLS tanpa client certificate sebagai mTLS.

Tujuh regression test lulus. Test memeriksa kasus pod/endpoint yang sedang terminasi, parsing timestamp, interval counter CPU, dan klasifikasi mutual TLS. Lulusnya test ini mendukung fungsi alat eksperimen; tidak membuktikan penyebab spike di sistem nyata.

## 11. Kondisi akhir dan pemulihan

- Seluruh 30 run selesai; 60/60 attach berhasil.
- Status NF stabil sebelum/sesudah setiap run terukur; UE restartCount 0.
- Seluruh pod aktif Ready pada pemeriksaan akhir; Metrics API berfungsi.
- Kelima service/timer yang dihentikan kembali aktif.
- Governor kembali `powersave` pada seluruh 12 CPU logis.
- Tidak ada error pemulihan yang tercatat.
- Attach akhir setelah pemulihan berhasil 2/2 UE.
- Kernel tidak diganti; CPU isolation/manual affinity/parameter SCTP tidak diubah.
- Alias alamat node lokal tetap dipertahankan untuk menjaga konektivitas cluster.

Tidak dilakukan rollback checkpoint karena kampanye berhasil dan treatment host dipulihkan. Pemulihan service/governor tidak berarti seluruh perbaikan project dan alamat node dibatalkan.

## 12. Kesimpulan teknis dalam bahasa sederhana

**Pertama, merapikan kondisi host memang disertai baseline yang lebih cepat dan lebih stabil dalam pengujian ini.** Kita sudah mencoba saran penghentian service dan pengaturan CPU pada kernel standar, bukan hanya menyebutkannya sebagai rencana.

**Kedua, hasil yang sama belum terlihat pada mTLS.** Artinya, mengurangi aktivitas host saja belum cukup menjelaskan atau menyelesaikan seluruh variasi latency. Respons governor juga bergantung pada frekuensi yang sudah dicapai workload sebelumnya.

**Ketiga, dua lonjakan 200 ms berhasil ditelusuri lebih jauh.** Waktu tambahan terutama berada sebelum AMF mencatat Registration Complete; sesudahnya PDU selesai sekitar 13–15 ms. Temuan ini lebih spesifik daripada pernyataan umum “PDU lambat”, tetapi penyebab jeda belum pasti.

Kalimat kesimpulan yang dapat dipakai untuk dosen:

> Pengendalian service non-esensial dan governor CPU pada kernel standar menunjukkan perbaikan kestabilan latency baseline pada pilot 2 UE, tetapi belum menunjukkan perbaikan yang konsisten pada konfigurasi SBI mTLS PERMISSIVE. Dua spike PDU pada baseline terutama bertepatan dengan jeda sekitar 200–205 ms antara log pengiriman Registration Complete oleh UE dan pencatatannya oleh AMF. Temuan ini mempersempit lokasi keterlambatan, namun belum membuktikan apakah mekanismenya berasal dari SCTP atau penjadwalan proses. Karena sampel kecil dan urutan treatment belum diacak, hasil dilaporkan sebagai observasi empiris, bukan kepastian kausal.

## 13. Yang belum dilakukan dan langkah lanjutan yang relevan

Belum dilakukan packet capture bersamaan dengan spike baru, trace scheduling beresolusi tinggi, eksperimen isolation/affinity, kontrol sidecar tanpa mTLS, randomisasi treatment, atau penggantian kernel.

Jika pertanyaan berikutnya adalah **penyebab pasti**, langkah yang relevan adalah menggabungkan packet capture SCTP, log aplikasi, dan trace scheduling pada satu timeline. Paket diperlukan untuk membedakan pesan yang belum tiba dari pesan yang sudah tiba tetapi belum diproses. Trace scheduling diperlukan untuk melihat apakah proses siap berjalan tetapi tertunda. Pengambilan trace sendiri perlu dibatasi dan overhead-nya diperiksa agar tidak mengubah perilaku yang sedang diteliti.

Mengulang latency saja tanpa bukti tambahan tersebut dapat menambah jumlah sampel, tetapi belum tentu menjawab mekanisme jeda. Pengujian lanjutan ini masih berupa rekomendasi; belum dilaksanakan dalam catatan ini.

## 14. Peta laporan dan bukti

- [Laporan pengukuran utama](variance_mitigation_20261007_retry_1018.md).
- [Draft update untuk dosen](update_dosen_variance_20261007.md).
- [CSV ringkasan enam kombinasi pengujian](../results/variance_mitigation_20261007_retry_1018/hasil_utama.csv).
- [Statistik per run](../results/variance_mitigation_20261007_retry_1018/run_level.csv).
- [Perbandingan statistik](../results/variance_mitigation_20261007_retry_1018/comparison.csv).
- [Perubahan persentase antar-treatment](../results/variance_mitigation_20261007_retry_1018/effects.csv).
- [Daftar spike PDU](../results/variance_mitigation_20261007_retry_1018/spikes_pdu_ge200ms.csv).
- [Pencocokan Registration Complete UE–AMF](../results/variance_mitigation_20261007_retry_1018/registration_complete_path.csv).
- [Waktu startup UE](../results/variance_mitigation_20261007_retry_1018/startup_timing_by_run.csv).
- [Resource NF, sidecar, MongoDB, dan UPF](../results/variance_mitigation_20261007_retry_1018/resource_by_run.csv).
- [Resource UE dari CRI](../results/variance_mitigation_20261007_retry_1018/ue_cri_resource_by_run.csv).
- [Ringkasan host per run](../results/variance_mitigation_20261007_retry_1018/host_by_run.csv).
- [Perbandingan historis](../results/variance_mitigation_20261007_retry_1018/historical_comparison.csv).
- [Hitungan route coverage](../results/variance_mitigation_20261007_retry_1018/coverage_route_counts.csv).
- [Catatan warm-up dan kode yang benar-benar dieksekusi](../results/variance_mitigation_20261007_retry_1018/artifacts/execution_notes.md).
- [Ringkasan validasi akhir](../results/variance_mitigation_20261007_retry_1018/artifacts/validation_summary.json).
- [State treatment dan pemulihan](../results/variance_mitigation_20261007_retry_1018/treatment_state.json).

Raw log/data tersimpan di subfolder `01_original`, `02_services_paused`, dan `03_services_paused_performance` pada direktori hasil kampanye. Laporan percobaan sebelumnya yang gagal preflight tetap disimpan; kegagalan tersebut tidak dihitung sebagai run berhasil pada kampanye ini.

Referensi umum yang sudah dipakai dalam laporan utama: [CPUFreq Linux](https://docs.kernel.org/admin-guide/pm/cpufreq.html), [isolasi CPU Linux](https://docs.kernel.org/admin-guide/cpu-isolation.html), [parameter SCTP Linux](https://docs.kernel.org/networking/ip-sysctl.html), dan [teori PREEMPT_RT](https://docs.kernel.org/core-api/real-time/theory.html). Referensi menjelaskan mekanisme umum; pembuktian penyebab pada eksperimen ini tetap memerlukan bukti kejadian yang bersangkutan.
