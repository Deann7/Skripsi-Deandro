# Audit data dan revisi skripsi

Audit 22 November 2026 di Ubuntu memakai arsip lokal repositori `Deann7/Skripsi-Deandro` dan naskah sumber `Skripsi_revisi_08_11_2026.docx`. Data AKS di bawah berasal dari arsip historis. A1 membaca data, konfigurasi, dan log lama tanpa perubahan. Rekomendasi naskah direkap di sini sesuai permintaan; folder ini berisi data dan bukti.

## Ringkasan temuan

- Bukti konfigurasi dan seri Prometheus mendukung UPF di luar sidecar pada kedua pengukuran mesh utama. Pengecualian port SCTP 38412 berlaku untuk AMF. Uji UPF dengan sidecar adalah pemeriksaan kelayakan terpisah.
- Overhead total attach berbasis median run sesi awal adalah **188,1% on-premises** dan **159,5% AKS**, dengan IK 95% masing-masing **178,2–192,7%** dan **130,2–192,8%**. Estimasi lama 193,8% dan 195,1% berasal dari mean per UE dan tetap dipertahankan di tabel deskriptifnya.
- Pada baseline 1 UE, median Registration/PDU/total adalah **25/217/242 ms**. Seluruh 20 PDU berada pada 214–222 ms. Belum tersedia pasangan log UE–AMF kampanye tersebut untuk mengaitkan jeda dengan delayed SACK.
- Audit menemukan **enam baris reset upstream** dalam satu artefak pemulihan. Baris tersebut memuat kegagalan verifikasi sertifikat. Frekuensi insiden stale pod IP lintas platform tidak dapat dihitung dari bukti ini.

## A1 · Audit arsip

### A1-1 — Status UPF Tahap 2

**UPF dikecualikan sepenuhnya dari injeksi sidecar pada kondisi pengukuran utama**, berdasarkan laporan Tahap 2 versi Git `5f8ae55`, bagian 3.1, yang menyebut anotasi `sidecar.istio.io/inject: "false"`, dan runbook `reports/tahap2-istio-mtls.md:45–69`. File `configs/open5gs-values.yaml` merupakan dasar Helm dengan anotasi UPF kosong; pengecualian on-premises ditambahkan melalui patch Deployment, sehingga nilai kosong dalam file dasar belum menunjukkan pod ikut mesh. Untuk AKS, values historis pada `0de33e1:configs/open5gs-values-aks.yaml` bagian `upf.podAnnotations` berisi `inject: "false"`.

Triangulasi hasil: kedua JSON historis mesh `results/resource_usage_mtls.json` dan `results/resource_usage_aks_mtls.json` memuat aplikasi UPF, tetapi tidak memuat seri container Envoy untuk UPF; sepuluh NF SBI mempunyai seri Envoy. Bukti numerik disarikan ke [resource_seri_terpilih.csv](data/resource_seri_terpilih.csv). Snapshot YAML pod UPF yang dipasangkan langsung dengan setiap run Tahap 2 **TIDAK DITEMUKAN**. Bukti laporan, konfigurasi, dan seri container konsisten dengan pengecualian penuh.

Perintah audit: `git show 5f8ae55:reports/tahap2-mtls.md`, `git show 0de33e1:configs/open5gs-values-aks.yaml`, dan `python3 hasil_revisi/audit_data.py`. Lihat [cuplikan anotasi](config/anotasi_tahap2_excerpt.txt). Uji UPF masuk mesh dan opsi pengecualian port didokumentasikan terpisah pada `reports/tahap3d-instruksi-validasi-pareto.md` dan `results/throughput_upf-in-mesh_FINDING.md`.

### A1-2 — Recreate UE dan cakupan handshake

[Skrip sesi awal on-premises](config/measure_attach_latency.py) baris 101–106 dan [skrip AKS](config/measure_attach_latency_aks.py) baris 106–111 menghapus pod UE aktif dan menunggu penggantinya dalam loop. Kedua skrip tidak memanggil restart NF per run. [Skrip load sweep](config/run_onprem_load_sweep.py) memisahkan `set_condition()` (rollout NF/NRF dan gNB saat pergantian kondisi), `set_ue_count()`, dan `one_attach()` (penggantian pod UE). Data historis tidak memuat daftar restartCount per NF di setiap run sesi awal, sehingga restart spontan tidak dapat diaudit lengkap.

Secara desain, ini cold attach dari sisi UE di atas core yang tetap aktif. Pool SBI yang bertahan dapat menggunakan koneksi ulang; attach tetap dapat memicu koneksi baru pada jalur atau pool tertentu. Metrik UE tidak mengatribusikan waktu handshake mTLS tersendiri. E4 akan memerlukan verifikasi handshake aktual agar efek restart NF tidak disalahartikan sebagai biaya TLS.

### A1-3 — Counter koneksi versus request Envoy

**TIDAK DITEMUKAN** snapshot bertimestamp yang menunjukkan pasangan `upstream_cx_total` dan `upstream_rq_total` per NF untuk sesi awal. Skrip audit menyisir 3.997 berkas teks/JSON/YAML/stats kandidat di `results/` dan `logs/`, termasuk direktori access log diagnostik dan pilot host. Hasil kandidat counter kosong pada [lingkup audit](data/lingkup_audit_log.json). Access log menunjukkan request dan status, bukan jumlah koneksi baru atau TLS handshake. Klaim kuantitatif rasio koneksi baru terhadap request tidak dapat dibuat.

### A1-4 — Pengukuran CPU/RAM

Sumber primer lokal: [skrip Prometheus on-premises](config/measure_resource_usage.py) dan [skrip AKS](config/measure_resource_usage_aks.py), fungsi `prom_query`, `generate_load` dan `main`. Query instant dipanggil pada akhir jendela. Kedua ekspresi berikut memakai selector namespace `open5gs`, seri nama container tidak kosong dan berbeda dari `POD`:

```promql
avg_over_time(rate(container_cpu_usage_seconds_total{namespace="open5gs",container!="",container!="POD"}[30s])[Ws:15s])
avg_over_time(container_memory_working_set_bytes{namespace="open5gs",container!="",container!="POD"}[Ws])
```

`Ws` diganti durasi aktual, misalnya `42s`. Nilai CPU dikali 1.000 untuk mCPU; RAM dibagi 2²⁰ untuk MiB. Beban berasal dari 10 pemicuan penggantian pod UE dengan interval sleep 4 detik. Nilai `end-start` pada empat JSON adalah **42/41 detik** on-premises (baseline/mesh) dan **43/43 detik** AKS. Langkah subquery CPU **15 detik**, range rate **30 detik**. Langkah subquery berbeda dari interval scrape aktual cAdvisor, yang historisnya **TIDAK DITEMUKAN** di values monitoring/arsip endpoint Prometheus. Filter namespace dan agregasi sepuluh NF SBI mengecualikan istiod, UPF, MongoDB, WebUI, UERANSIM, dan iperf3. CPU 12,54 mCPU adalah penjumlahan rata-rata laju CPU aplikasi sepuluh NF pada jendela baseline, bukan kapasitas yang dialokasikan atau puncak. Hasil 12,5358 diperoleh dari seri arsip.

Request/limit sidecar dan concurrency worker Envoy **TIDAK DITEMUKAN untuk sesi awal** pada values, laporan Tahap 2 dan 3, serta arsip JSON pengukuran. Laporan SACK Oktober mencatat limit dua CPU pada sidecar pada kampanye berbeda; nilai itu tidak dipindahkan ke sesi awal. Load sweep memakai `kubectl top pod --containers` sesudah tiap run. Angka rerata CPU/RAM dalam sesi awal, snapshot load sweep dan pilot bukan satu seri yang homogen.

### A1-5 — iperf3

Kedua [skrip on-premises](config/measure_throughput.py) dan [AKS](config/measure_throughput_aks.py) memakai pola persis dengan dua IP dinamis:

```text
kubectl exec -n open5gs <POD_UE> -- iperf3 -c <IP_POD_IPERF3_SERVER> -B <IPv4_UESIMTUN0> -t 10 -J
```

Klien pada UE mengirim ke server (uplink UE), satu stream TCP default karena `-R`, `-P` dan `-u` tidak dipakai. Server adalah pod `iperf3-server` di namespace `open5gs` pada deployment yang sedang diuji. Sumber IP server berasal dari `status.podIP`; sumber bind dari `ip -4 -o addr show uesimtun0`. Statistik yang dilaporkan adalah `end.sum_received.bits_per_second / 1e6`. Hitung nilai valid pada `results/throughput_*.csv`: on-premises baseline **9/10**, mesh **10/10**, AKS **10/10** per kondisi. Mean receiver masing-masing 307,04 / 306,80 dan 615,03 / 608,74 Mbps. Perbandingan 307 vs 615 Mbps tidak mengisolasi faktor node, virtualisasi, CNI, MTU, dan sesi.

### A1-6 — Analisis sesi awal per run

Sumber raw: `results/attach_latency-tahap1.csv`, `attach_latency.csv`, `attach_latency_aks_no-zt.csv`, dan `attach_latency_aks_mtls.csv`. Salinan asli sesi awal dan load sweep ada di [data/raw/](data/raw/). Sumber dan checksum terdaftar di [sumber_data.csv](data/sumber_data.csv). [per_ue.csv](data/per_ue.csv) menyalin observasi yang dinormalisasi, [per_run.csv](data/per_run.csv) merangkum tiap run, dan [ringkasan.csv](data/ringkasan.csv) menyimpan ukuran serta CI. Tidak ada run sesi awal yang kehilangan satu dari dua UE.

| Platform | Median baseline → mesh (ms) | p95 baseline → mesh (ms) | SD baseline → mesh (ms) | Selisih dan IK 95% (ms) | Overhead dan IK 95% |
|---|---:|---:|---:|---:|---:|
| On-premises, 30 run/kondisi | 37,75 → 108,75 | 44 → 149 | 4,79 → 14,87 | 71,00 [69,25; 72,25] | 188,1% [178,2; 192,7] |
| AKS, 10 run/kondisi | 40,75 → 105,75 | 50 → 264 | 4,65 → 49,62 | 65,00 [59,50; 77,25] | 159,5% [130,2; 192,8] |

### A1-7 — Selisih absolut dan IK load sweep

| UE | Median baseline (ms) | Median mesh (ms) | Selisih (ms) | IK 95% selisih (ms) | Overhead |
|---:|---:|---:|---:|---:|---:|
| 1 | 242,00 | 301,50 | 59,50 | 57,00–61,50 | 24,6% |
| 2 | 62,00 | 169,00 | 107,00 | 103,50–111,25 | 172,6% |
| 4 | 64,25 | 167,50 | 103,25 | 95,00–110,50 | 160,7% |
| 8 | 96,25 | 182,00 | 85,75 | 80,00–95,00 | 89,1% |
| 16 | 146,25 | 229,25 | 83,00 | 62,50–106,25 | 56,8% |
| 32* | 200,75 | 229,00 | 28,25 | 3,00–58,00 | 14,1% |

Berkas asli: `results/load_sweep_raw_20260922-130816.csv` (1–16 UE) dan `results/load_sweep_raw_20260923-141752.csv` (32 UE, sesi lain). Setiap sel satu kondisi dan satu beban berisi 20 run. Dibanding rangkuman lama, interval dibangun ulang dengan 10.000 resample dan seed 20261122. Kolom `ci95_bawah/atas` adalah CI median dalam satu kondisi; kolom `ci95_selisih_*` dan `ci95_overhead_*` adalah CI kontras. Bootstrap memakai sampling independen per arm, bukan memasangkan run berdasarkan indeks, dengan persentil 2,5% dan 97,5%. P95 menggunakan nearest-rank dan SD adalah SD sampel. Gambar 5.1 dibangun dari CSV yang sama dan memisahkan titik 32 UE.

### A1-8 — Lokasi anomali 1 UE

[Ringkasan fase](data/load_sweep_1ue_fase.csv) dan [data 40 UE](data/load_sweep_1ue.csv) menunjukkan baseline Registration 23–26 ms (median 25,0), PDU 214–222 ms (median 217,0), total median 242,0, dan 20/20 PDU ≥200 ms. Mesh pada 1 UE mencatat median 68,0 / 232,5 / 301,5 ms; 20/20 PDU ≥200 ms. Ini pola sistematis dalam sesi tersebut, bukan satu run ekstrem. [Bukti run 01](log_contoh/baseline_1ue_run01_record.csv) berisi 25/218/243 ms, dengan metadata UTC run.

**TIDAK DITEMUKAN** log UE–AMF bertimestamp yang cocok untuk 1 UE sesi 22 September. Pencarian mencakup `logs/`, direktori log diagnostik, direktori packet trace dan arsip load sweep. `one_attach()` pada skrip historis mengambil log untuk parsing tetapi tidak mengarsip pasangan log UE–AMF per run. Rekor CSV memuat lama interval dan waktu mulai/selesai run, bukan timestamp Registration Complete atau cap waktu AMF. Contoh CSV di atas dipakai sebagai bukti fase, bukan rekonstruksi log yang hilang. Trace 2/8 UE dijalankan pada kampanye lain; penyebab pada 1 UE tetap terbuka.

### A1-9 — Provisioning 32 UE

[Skrip load sweep](config/run_onprem_load_sweep.py) menjalankan `imsi(index)`, `provision_subscribers(max_ue)`, dan `set_ue_count(count)`. Dua IMSI awal berasal dari provisioning awal. Untuk 32, Job `load-sweep-subscribers` memakai image `gradiant/open5gs-dbctl:0.10.3` dan menambahkan IMSI berakhiran 003–032 ke `mongodb://open5gs-mongodb/open5gs` melalui `open5gs-dbctl add_ue_with_slice <IMSI> <K> <OPC> internet 1 0x111111`. Pod Job tidak diinjeksi. Argumen Deployment `ueransim-gnb-ues`, kontainer `ues`, adalah `["ue", "-n", "32"]` pada titik 32 UE. UE menggunakan IMSI awal berakhiran 001 dan indeks berurutan. Perintah provisioning historis memperbolehkan error per entri (`|| true`), sehingga Job Complete saja bukan verifikasi semua subscriber. Raw 32 UE berisi IMSI 001–032 dan 20/20 run sukses per kondisi. Cuplikan lengkap yang telah disamarkan tersedia di skrip dan values pada config/.

### A1-10 — Prosedur kampanye SCTP delayed SACK

Bukti: `reports/causal_trace_sctp_sack_intervention_20261020.md`, `scripts/run_causal_trace_campaign.py:21,210–215,273,418`, serta arsip `results/causal_trace_sctp_socket_delay_20261020/`.

1. Pilih asosiasi SCTP aktif AMF–gNB pada testbed; identifikasi port SCTP 38412 dan endpoint gNB pada arsip. Pod gNB dan asosiasi dipertahankan. Detail parameter: `getsockopt(..., IPPROTO_SCTP, SCTP_DELAYED_SACK, ...)` untuk baca, `setsockopt(..., IPPROTO_SCTP, SCTP_DELAYED_SACK, ...)` untuk atur, lalu baca kembali. Struktur memuat ID asosiasi, delay ms dan frekuensi SACK; frekuensi tetap 2. **TIDAK DITEMUKAN** baris command historis dari helper yang memanggil API socket. Nilai dan bukti readback tersimpan; tidak dibuat perintah helper pengganti seolah merupakan artefak historis.
2. Run A 200 ms, B 20 ms, A2 200 ms, masing-masing 10 run dengan 8 UE. B preflight pertama gagal hak capture sebelum pengukuran dan dikecualikan. Gunakan bukti pass [socket_intervention.json](log_contoh/socket_intervention.json), [socket_set_200.json](log_contoh/socket_set_200.json) dan [readback akhir](log_contoh/socket_after_all_campaigns.json).
3. Perintah historis generator capture adalah `tcpdump -i any -nn -s 256 -U -w <FILE_PCAP> 'sctp port 38412 or tcp port 7777 or udp port 2152 or udp port 4997'`. Skrip memulai capture sebelum attach dan mengambil log Kubernetes dengan `--timestamps=true`. Host tunggal dan UTC menjadi basis pencocokan timestamp UE/AMF/pcap. Kampanye 19 Oktober memiliki snapshot NTP aktif; hasil kalibrasi offset spesifik antarsumber pada 20 Oktober **TIDAK DITEMUKAN**.
4. Parsing arsip memasangkan DATA TSN dengan SACK kumulatif pertama yang mengakuinya. Dua kejadian A2 dipadankan dengan log UE dan AMF, lihat [timeline](log_contoh/spike_packet_timing_excerpt.txt). Snaplen 256 byte membatasi dekode NGAP. Raw UE A/B/A2 tersedia melalui indeks sumber; kolom sack_ms hanya diisi pada dua korelasi per UE yang terdokumentasi.

### A1-11 — Error discovery yang dapat dihitung

| Indikator | Baris log unik dapat dihitung | Temuan lain |
|---|---:|---|
| HTTP response 400 | 0 | Catatan Tahap 2 melaporkan error pada discovery NSSF; raw terkait **TIDAK DITEMUKAN**. |
| HTTP response 403 | 0 | Catatan Tahap 2 melaporkan S-NSSAI tidak cocok; raw terkait **TIDAK DITEMUKAN**. |
| PAYLOAD_NOT_FORWARDED | 0 | Ada dalam catatan diagnosis restart NF; raw terkait **TIDAK DITEMUKAN**. |
| upstream_reset_before_response_started | 6 | Satu log pemulihan 7 Oktober; memuat `CERTIFICATE_VERIFY_FAILED`. |

Sumber: [indeks baris per artefak](data/discovery_error_per_file.csv), [cuplikan raw](log_contoh/discovery_error.txt), [definisi pola dan lingkup](audit_data.py), `reports/tahap2-mtls.md:31–33`. Skrip membuang file log identik, menyajikan jumlah baris teks unik dan membedakan teks raw dari narasi laporan. Nol adalah hasil penelusuran arsip, bukan insidensi nol. Enam baris dapat berasal dari retry, bukan enam insiden independen. Tidak ada klaim insidensi atau penyebab cache IP yang berlaku umum lintas platform.

### A1-12 — Lampiran dan reproduksibilitas

[config/](config/) memuat values Helm dua deployment, manifest PeerAuthentication dan iperf3, cuplikan anotasi UPF/AMF serta skrip resource dan ekstraksi timestamp. [Asal salinan](config/asal_berkas.txt) memetakan nama ke file sumber. Nilai autentikasi lab disamarkan untuk paket yang siap ditinjau sebelum masuk Git. File asli tetap tersedia pada path sumber. Repositori: [Deann7/Skripsi-Deandro](https://github.com/Deann7/Skripsi-Deandro). Bagian ini dan A1-9 menjelaskan cara membaca konfigurasi dan mengulang provisioning lab.

## A2 · Eksperimen tambahan di on-premises

| ID | Status | Syarat bila dipilih |
|---|---|---|
| E1 | Selesai | Prioritas tertinggi. 2 UE on-premises, baseline/sidecar+DISABLE/PERMISSIVE. Verifikasi inbound dan outbound serta rute sebenarnya. ≥20 run per kondisi; imbangi urutan blok. |
| E2 | Selesai | Baseline 1 UE, reversal 200/20/200 ms, ≥10 run per blok, rekam UE–gNB–AMF sebelum attach. |
| E3 | Selesai | Baseline 2 UE, reversal setara dengan capture packet dan timestamp sinkron. |
| E4 | Opsi tindak lanjut | Perbandingan koneksi hangat/dingin; restart NF mengubah lebih dari handshake, sehingga perlu verifikasi koneksi baru dan preflight. |

<!-- E1_E3_RESULTS_BEGIN -->
### Hasil kampanye di Ubuntu

Urutan yang dirancang untuk E1 adalah **A–B–C–C–B–A**, 10 run per blok dengan 2 UE. A adalah baseline tanpa sidecar SBI. B memakai sidecar, namespace PeerAuthentication DISABLE, dan DestinationRule tls.mode DISABLE per layanan SBI. C mengembalikan PERMISSIVE. Status xDS memeriksa konfigurasi outbound layanan SBI bernama di setiap Envoy. Pemeriksaan konfigurasi tidak menyatakan semua request pada C benar-benar memakai mTLS.

E2 (1 UE) dan E3 (2 UE) memakai baseline tanpa sidecar serta blok 200→20→200 ms. Capture NGAP/SCTP dimulai sebelum penggantian pod UE. Pasangan DATA→SACK diperoleh dari TSN dan ACK kumulatif pada endpoint aktual, lalu digolongkan per run. Nilai packet-level berguna untuk interpretasi mekanisme. Beberapa chunk dapat diakui oleh satu SACK. Nilai sack_ms turunan hanya diisi bila kandidat berbasis overlap waktu unik pada log UE dan capture. Pencocokan waktu tidak mendekode payload NGAP ke IMSI.

| Tahap | Status |
|---|---|
| E1 | completed |
| E2 | completed |
| E3 | completed |
| restoration | verified |

Latensi dihitung dari UE sukses di setiap run; satu run tanpa UE sukses tetap masuk denominator keberhasilan. Unit bootstrap adalah run dengan 10.000 resample (seed 20261122). P95 memakai nearest-rank. IK memakai pengambilan ulang run per kondisi, sehingga tidak mengukur ketidakpastian akibat urutan blok, restart antarkondisi, atau perubahan sesi.

| Kampanye | Kondisi/blok | Run dengan latensi/total | Attach | Median total (ms) | p95 total (ms) | SD total (ms) | Median p95 PDU (ms) | PDU ≥200 ms | DATA–SACK p95 (ms) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| E1 | baseline_no_mtls | 19/20 | 38/40 | 30,50 | 51,00 | 5,48 | 12,00 | 0 | — |
| E1 | sidecar_plaintext | 18/20 | 36/40 | 91,50 | 269,50 | 43,97 | 33,50 | 2 | — |
| E1 | sbi_mtls_permissive | 19/20 | 38/40 | 96,00 | 145,00 | 17,46 | 39,00 | 0 | — |
| E2 | A / 200 ms | 10/10 | 10/10 | 224,00 | 226,00 | 2,31 | 210,50 | 10 | 207,17 |
| E2 | B / 20 ms | 10/10 | 10/10 | 41,50 | 45,00 | 1,87 | 28,50 | 0 | 21,44 |
| E2 | A2 / 200 ms | 10/10 | 10/10 | 226,50 | 231,00 | 3,30 | 213,50 | 10 | 206,54 |
| E3 | A / 200 ms | 10/10 | 20/20 | 32,25 | 37,50 | 2,77 | 14,00 | 0 | 206,63 |
| E3 | B / 20 ms | 10/10 | 20/20 | 32,75 | 35,50 | 2,06 | 14,00 | 0 | 21,32 |
| E3 | A2 / 200 ms | 10/10 | 20/20 | 33,25 | 37,50 | 2,40 | 14,00 | 0 | 204,78 |

| Kampanye | Kontras | Selisih total (ms) | IK 95% (ms) | Overhead | IK 95% (%) |
|---|---|---:|---:|---:|---:|
| E1 | sidecar_plaintext − baseline_no_mtls | 61,00 | 57,50 sampai 65,50 | 200,00% | 177,69 sampai 220,00 |
| E1 | sbi_mtls_permissive − sidecar_plaintext | 4,50 | -0,50 sampai 23,50 | 4,92% | -0,52 sampai 26,26 |
| E1 | sbi_mtls_permissive − baseline_no_mtls | 65,50 | 62,00 sampai 83,50 | 214,75% | 193,85 sampai 283,05 |
| E2 | B − A | -182,50 | -186,00 sampai -179,00 | -81,47% | -82,30 sampai -80,58 |
| E2 | A2 − A | 2,50 | -2,50 sampai 7,00 | 1,12% | -1,11 sampai 3,12 |
| E3 | B − A | 0,50 | -2,50 sampai 3,00 | 1,55% | -7,14 sampai 9,60 |
| E3 | A2 − A | 1,00 | -2,00 sampai 4,25 | 3,10% | -5,71 sampai 13,39 |

Artefak pengukuran: [per_ue_baru.csv](data/eksperimen_20261122/per_ue_baru.csv), [per_run_baru.csv](data/eksperimen_20261122/per_run_baru.csv), [ringkasan_per_blok.csv](data/eksperimen_20261122/ringkasan_per_blok.csv), [ringkasan_baru.csv](data/eksperimen_20261122/ringkasan_baru.csv), [kontras_baru.csv](data/eksperimen_20261122/kontras_baru.csv), [resource_per_run.csv](data/eksperimen_20261122/resource_per_run.csv), [gnb_ip_per_run.csv](data/eksperimen_20261122/gnb_ip_per_run.csv), [data_sack_per_packet.csv](data/eksperimen_20261122/data_sack_per_packet.csv), [spike_timeline_baru.csv](data/eksperimen_20261122/spike_timeline_baru.csv), [per_ue_dengan_korelasi.csv](data/eksperimen_20261122/per_ue_dengan_korelasi.csv), [initial.json](data/eksperimen_20261122/initial.json), [final.json](data/eksperimen_20261122/final.json).

<!-- E1_E3_RESULTS_END -->

### Interpretasi eksperimen tambahan

**Pemulihan terverifikasi.** Spesifikasi PeerAuthentication PERMISSIVE, daftar DestinationRule, anotasi injeksi sepuluh NF, dan argumen UE cocok dengan snapshot awal. Pod aktif Ready dan uji akhir menyelesaikan 2/2 attach. Asosiasi SCTP aktif setelah pemulihan juga terbaca 200 ms dengan frekuensi SACK 2. [Bukti pemulihan](data/eksperimen_20261122/final.json) · [Readback final](data/eksperimen_20261122/socket_verifikasi_final.txt).

- **E1 · Kontrol sidecar tanpa mTLS.** Median total attach per run pada A/B/C adalah **30,50 / 91,50 / 96,00 ms**. B − A = **+61,00 ms** (IK bootstrap 95% **57,50 hingga 65,50 ms**); C − B = **+4,50 ms** (IK **−0,50 hingga 23,50 ms**); C − A = **+65,50 ms** (IK **62,00 hingga 83,50 ms**). Perbedaan terbesar tampak ketika sidecar dan jalur proxy ditambahkan dalam kontrol plaintext. Tambahan latensi pada perpindahan dari B ke PERMISSIVE belum terukur dengan jelas. C tetap merupakan konfigurasi dengan kemungkinan coverage parsial, sehingga selisih C − B tidak mengestimasi biaya kriptografi TLS untuk setiap request. Di kedua blok B, 0 dari 100 entri cluster outbound SBI yang diperiksa memiliki konfigurasi TLS; di kedua blok C, 100 dari 100 mendukung opsi TLS. Bukti xDS tidak mengukur persentase request terenkripsi.
- **Resource E1.** Pada 20 snapshot lengkap per kondisi, median CPU/RAM Envoy adalah 31,0 mCPU/345 MiB di B dan 50,5 mCPU/354 MiB di C. Median CPU/RAM aplikasi NF A/B/C adalah 10/10/14 mCPU dan 91/91/91 MiB. Ini pembacaan pasca-run dari Metrics API, sehingga tidak mengukur puncak atau biaya CPU per attach. Umur sampel Metrics API tidak diarsipkan.
- **Kegagalan attach E1.** Ketiga kondisi diukur **20 run** masing-masing. Keberhasilan UE A/B/C adalah **38/40, 36/40, dan 38/40**. Empat run gagal untuk kedua UE. Semua menulis `Cell selection failure` dan memilih IP gNB sebelumnya yang berbeda dari IP modal pada run sukses di blok yang sama. Tiga kejadian terjadi lintas A/B/C, dan satu lagi pada blok ulangan B. Data ini mengarah ke pemilihan endpoint gNB lama setelah rollout, dengan mekanisme cache/resolver yang belum ditelusuri. Ini kasus berbeda dari discovery IP antar-NF pada A1-11. Statistik latensi E1 memakai 19/18/19 run dengan data; p95 nearest-rank menjadi nilai maksimum dalam tiap kelompok pada ukuran tersebut. [Cuplikan log UE](log_contoh/e1_attach_gagal_excerpt.txt).
- **E2 · Anomali baseline 1 UE.** Saat setting 200→20→200 ms, median PDU **210,50 → 28,50 → 213,50 ms** dan p95 DATA→SACK **207,166 → 21,439 → 206,538 ms**. Kasus PDU ≥200 ms: **10/10 → 0/10 → 10/10**, dengan 30/30 attach. Median total attach turun **182,50 ms** pada B dibanding A (IK **−186,00 hingga −179,00 ms** untuk B − A). Dalam 19 dari 20 spike, parser menemukan kandidat overlap temporal DATA→SACK ≥190 ms di sekitar interval PDU. Perubahan dan pembalikan hasil mendukung peran delayed SACK dalam reproduksi baseline 1 UE yang baru. Rekaman historis median total 242 ms masih tidak memiliki log UE–AMF dan capture yang cocok. [Cuplikan tiga blok E2](log_contoh/e2_reversal_excerpt.txt).
- **E3 · Baseline 2 UE.** Ketiga blok menyelesaikan **60/60 attach** dan tidak mengamati PDU ≥200 ms. Walaupun p95 DATA→SACK bergeser **206,626 → 21,322 → 204,783 ms**, median p95 PDU per run tetap **14,00 ms** di ketiga blok. Selisih median total B − A hanya **+0,50 ms** (IK **−2,50 hingga +3,00 ms**). Jadi perubahan timer terlihat pada tingkat paket, sementara spike baseline dua UE lama tidak direproduksi dalam sesi ini. Hasil ini membatasi klaim bahwa waktu tunggu SACK selalu berada di jalur kritis PDU.
- **Batas rancangan.** E1 adalah satu sesi dengan rollout per pergantian kondisi. Urutan A–B–C–C–B–A mengurangi ketimpangan urutan tetapi tidak menghapus drift waktu atau pengaruh endpoint. Pada E2/E3, tiga blok berurutan memakai socket AMF–gNB yang sama, dengan frekuensi SACK tetap dua. Pada readback mentah, gunakan dua elemen terakhir untuk delay dan frekuensi. Pencocokan paket memakai arah dan TSN pada asosiasi yang ditentukan. E4 tetap merupakan opsi khusus untuk mengisolasi koneksi baru, di luar E1–E3 yang didefinisikan pada instruksi eksekusi.

## B · Rekap perubahan yang disarankan per bagian

| Bagian skripsi | Perubahan berdasarkan audit |
|---|---|
| Abstrak dan Bab 6 | Jadikan 188,1% dan 159,5% sebagai estimasi utama berbasis run dengan IK. Pertahankan mean UE untuk tabel deskriptif. Batasi kesimpulan throughput ke lintasan TCP yang diuji. |
| Bab 1 | Gunakan istilah biaya konfigurasi mesh SBI mTLS PERMISSIVE. Sebut mTLS sebagai satu kontrol ZTA dan gunakan arah evaluasi empiris di 1.3. |
| Bab 2 | Selaraskan kontribusi dan pemetaan literatur dengan Bab 6. Perbaiki pembanding Bremler-Barr, venue Kulkarni, dan gunakan RFC 9260 untuk SCTP. Tambahkan teori delayed-SACK, perbedaan kebijakan inbound dan outbound Istio, serta unit analisis dan bootstrap. |
| Bab 3 | Baca STRICT dan UPF dalam mesh sebagai uji kelayakan. Perbandingan data operasional pada konfigurasi gagal tidak tersedia. |
| Bab 4 | Sebut desain kuasi-eksperimental. Dokumentasikan Tahap 3 AKS dengan dua kondisi, UPF tanpa sidecar, 32 subscriber, penggantian pod UE, query CPU/RAM, iperf3 dan ancaman validitas. Untuk data baru, jelaskan kontrol E1 (PeerAuthentication dan DestinationRule DISABLE) serta pembacaan socket dan capture E2/E3. |
| Bab 5 | Tambahkan selisih absolut dan IK pada Tabel 5.10. Jelaskan PDU 214–222 ms pada data historis 1 UE, sembilan transfer baseline valid, dan batas bukti error discovery. Tambahkan E1 sebagai pembanding tiga kondisi, E2 sebagai reproduksi anomali baseline 1 UE, dan E3 sebagai batas generalisasi ke 2 UE. Jaga agar hasil baru dan historis tetap terpisah. |
| Singkatan dan lampiran | Tambahkan CI, IK, SACK, TSN dan UTC. Gunakan bukti konfigurasi, CSV, dan skrip dalam paket ini untuk lampiran. |
- B3: judul dan struktur Bab 3 tetap sebagaimana naskah disetujui sebelumnya. Catatan kajian literatur lokal menyatakan penelusuran web termasuk arXiv dengan 12 kata kunci pada dua sesi dan kriteria inklusi 2019–2026. Rekam lengkap database, query bertanggal, dan log screening **TIDAK DITEMUKAN**. Naskah menyebut kajian pendahuluan dengan alur yang terinspirasi PRISMA. PDF Bremler-Barr serta paper dan disertasi Kulkarni ditemukan di `Referensi/Data-Skripsi-main/SLR-ZeroTrust-5G-AKS/papers/`. Ketiga angka Kulkarni adalah Registration/PDU/total setup (28%/26%/32%); testbed CloudLab dan Istio 1.22.1 terverifikasi. Generalisasi klaim CPU “2–3 kali” Bremler-Barr dihapus; hasilnya bergantung pada workload dan mesh.

Rujukan koreksi teori: [RFC 9260 §6.2](https://www.rfc-editor.org/rfc/rfc9260.html#section-6.2), [Istio PeerAuthentication](https://istio.io/latest/docs/reference/config/security/peer_authentication/), [Istio PassthroughCluster](https://istio.io/latest/blog/2019/monitoring-external-service-traffic/), dan [naskah penulis Kulkarni dan Fahmy](https://www.cs.purdue.edu/homes/fahmy/papers/2024SecureFutureG.pdf).

## Cara membangun ulang di Ubuntu

Dari root repositori, gunakan:

```bash
python3 hasil_revisi/audit_data.py
python3 hasil_revisi/salin_bukti.py
python3 hasil_revisi/gambar_load_sweep.py
python3 hasil_revisi/rekap_eksperimen.py hasil_revisi/data/eksperimen_20261122
```

`audit_data.py` dan `salin_bukti.py` memakai Python standar. Gambar load sweep perlu `rsvg-convert`. Analisis capture E2/E3 memerlukan `tcpdump` untuk membaca pcap. Untuk membedakan perubahan saat staging, jalankan `git status --short -- hasil_revisi/`.
