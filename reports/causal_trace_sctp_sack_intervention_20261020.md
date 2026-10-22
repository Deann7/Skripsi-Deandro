# Investigasi kausal spike PDU sekitar 200 ms — 20 Oktober 2026

## Ringkasan temuan

Kampanye A–B–A memberi bukti kuat bahwa delayed SACK SCTP sebesar 200 ms pada socket AMF–gNB merupakan pemicu utama tail PDU sekitar 200 ms yang terlihat pada testbed ini. Saat nilai socket diturunkan sementara menjadi 20 ms, tail DATA→SACK turun dari sekitar 207 ms menjadi sekitar 21 ms dan tidak ada PDU latency ≥200 ms pada 80 UE. Setelah nilai dikembalikan ke 200 ms, tail DATA→SACK kembali sekitar 207 ms dan dua PDU spike kembali muncul. Keberhasilan attach tetap 100% pada ketiga blok.

Hubungannya bukan deterministik: PDU spike muncul pada 5/80 UE di blok 200 ms pertama, 0/80 pada 20 ms, lalu 2/80 saat 200 ms dipulihkan. Jadi timer 200 ms menjelaskan mekanisme jeda yang berulang, tetapi apakah jeda itu merambat ke latency PDU bergantung pada urutan dan timing trafik pada tiap run. Data tidak mendukung klaim bahwa setiap SACK tertunda selalu menghasilkan PDU spike.

## Tujuan

Menguji apakah jeda sekitar 200 ms berasal dari delayed SACK SCTP pada jalur NGAP AMF–gNB, atau dari CPU scheduling, CPU quota, maupun proses lain di host. Eksperimen ini menambahkan intervensi langsung pada socket aktif dan pembalikan nilai (A–B–A), sambil mempertahankan testbed dan beban UE.

## Lingkungan dan rancangan

Testbed on-premises: Ubuntu 22.04.5, kernel 6.8.0-138-generic, k3s 1.36.3+k3s1, Open5GS 2.7.0, UERANSIM 3.2.6, dan Istio 1.24.2. Beban tiap blok: delapan UE konkuren, mTLS SBI dalam mode PERMISSIVE, 10 run; 80 attach per blok. Semua attach berhasil.

Intervensi hanya mengubah opsi `SCTP_DELAYED_SACK` pada socket SCTP AMF yang telah menerima koneksi dari gNB `10.42.0.92:57203`, melalui AMF `10.42.0.235:38412`. Frekuensi SACK dipertahankan 2. Readback pada socket menunjukkan nilai 200 ms sebelum eksperimen, 20 ms selama blok intervensi, dan 200 ms setelah pemulihan. Tidak ada perubahan sysctl global, kernel, service, konfigurasi CPU, resource Kubernetes, atau konfigurasi permanen Open5GS. Pod gNB dan asosiasi SCTP dipertahankan; pod UE direstart antar-run sesuai prosedur kampanye.

| Blok | Opsi delayed SACK | Waktu kampanye | Run | UE attach |
|---|---:|---|---:|---:|
| A — awal | 200 ms | 02:37 UTC | 10 | 80/80 |
| B — intervensi | 20 ms | 02:46–02:49 UTC | 10 | 80/80 |
| A2 — pembalikan | 200 ms | 02:50–02:52 UTC | 10 | 80/80 |

Satu percobaan preflight 20 ms sebelumnya berhenti sebelum run terukur karena `tcpdump` tidak memiliki hak capture jaringan. Percobaan itu dikecualikan dari analisis. Setelah capture dijalankan dengan hak yang sesuai, kampanye B selesai normal. Data mentah dari percobaan preflight tetap disimpan terpisah.

## Hasil latency

Angka berikut adalah statistik deskriptif dari 80 UE per blok. UE dalam run yang sama bukan sampel eksperimen independen; karena itu ringkasan run-level juga disertakan di CSV hasil.

| Blok | Registration median / p95 / SD | PDU median / p95 / SD | Total attach median / p95 / SD | PDU ≥200 ms | Attach berhasil |
|---|---:|---:|---:|---:|---:|
| A, 200 ms | 98 / 142 / 24.80 ms | 41 / 229 / 46.60 ms | 139 / 272 / 42.03 ms | 5/80 (5 run) | 80/80 |
| B, 20 ms | 95 / 133 / 21.27 ms | 41 / 54 / 8.08 ms | 135.5 / 182 / 24.34 ms | 0/80 | 80/80 |
| A2, 200 ms | 91 / 130 / 21.53 ms | 40 / 56 / 30.95 ms | 133.5 / 191 / 32.85 ms | 2/80 (2 run) | 80/80 |

Dibandingkan A, blok B menurunkan PDU p95 sebesar 76.4% (229 menjadi 54 ms) dan SD PDU pooled sebesar 82.7% (46.60 menjadi 8.08 ms). Median PDU tetap 41 ms pada A dan B; perubahan utamanya berada di ekor distribusi, bukan pergeseran latency tipikal. Registration juga relatif stabil, sehingga lokasi perbedaan ada pada fase PDU, bukan Registration.

Pembalikan A2 mengembalikan dua outlier PDU, maksimum 235 ms. Karena hanya 2/80 UE yang terkena, pooled p95 A2 tetap 56 ms dan tidak menggambarkan dua outlier tersebut dengan baik. Ini menunjukkan mengapa maksimum, hitungan spike, dan hasil per-run perlu dilaporkan bersama p95.

### Statistik dengan unit run

Setiap run diringkas terlebih dahulu menjadi p95 dari delapan UE, lalu distribusinya dibandingkan antarrun. Median run-level PDU p95 adalah 147.5 ms pada A, 49.5 ms pada B, dan 53.0 ms pada A2. SD antarrun untuk PDU p95 masing-masing 92.19, 3.65, dan 76.80 ms. Bootstrap 95% CI untuk median run-level PDU p95 adalah A `[55, 232]` ms, B `[48, 55]` ms, dan A2 `[44, 140.5]` ms. Dengan hanya 10 run per blok, interval ini bersifat deskriptif dan tidak ditafsirkan sebagai uji konfirmatori.

## Hasil packet capture dan korelasi spike

Paket capture difilter pada asosiasi gNB `10.42.0.92:57203` menuju AMF `10.42.0.235:38412`, lalu setiap DATA TSN dipasangkan dengan SACK kumulatif pertama dari AMF yang mengakui TSN tersebut. Hasilnya:

| Blok | Sampel DATA→SACK | Median | p95 | Maksimum | Sampel ≥190 ms |
|---|---:|---:|---:|---:|---:|
| A, 200 ms | 558 | 2.41 ms | 206.91 ms | 208.91 ms | 57 DATA chunks |
| B, 20 ms | 590 | 6.74 ms | 20.97 ms | 22.03 ms | 0 |
| A2, 200 ms | 555 | 2.60 ms | 206.95 ms | 208.95 ms | 59 DATA chunks |

Jumlah DATA chunk yang tertunda bukan jumlah kejadian independen: beberapa chunk dapat diakui oleh SACK yang sama. Perubahan timer, bukan p95 latency tipikal, yang menjelaskan pergeseran tajam pada ekor DATA→SACK. Pada kedua blok 200 ms, ekor kembali dekat batas 200 ms; pada blok 20 ms, seluruh sampel DATA→SACK berada di bawah 22.1 ms.

Dua PDU spike yang tertangkap di A2 cocok dengan jeda paket per-kejadian:

| Run / UE | Registration | PDU | DATA→SACK yang cocok | AMF wakeup→dispatch maksimum | CPU AMF terjadwal selama interval |
|---|---:|---:|---:|---:|---:|
| A2 run 04 / IMSI …006 | 49 ms | 235 ms | 203.16 ms | 8 μs | 1.446 ms |
| A2 run 07 / IMSI …006 | 51 ms | 227 ms | 205.20 ms | 5 μs | 1.089 ms |

Timeline dua kasus A2 memperlihatkan bagaimana jeda itu masuk ke latency UE. UE mencatat `Sending PDU Session Establishment Request` pada milidetik yang sama dengan pengiriman Registration Complete. DATA gNB→AMF yang cocok mendapat SACK 203–205 ms kemudian. DATA gNB→AMF berikutnya muncul hanya 57–66 μs setelah SACK; log AMF mulai mencatat DNN/session UE dalam 0.6–0.7 ms setelah SACK, dan UE menerima PDU Accept 22–32 ms sesudahnya.

| Run / UE | PDU Request di UE | DATA gNB→AMF / TSN | SACK AMF→gNB | DATA berikutnya setelah SACK | AMF mencatat DNN | PDU Accept UE | PDU latency |
|---|---|---|---|---|---|---|---:|
| A2 run 04 / …006 | 02:51:33.866025 | 02:51:33.865762 / 1365516734 | 02:51:34.068919 | 02:51:34.068985 (+66 μs) | 02:51:34.069594 | 02:51:34.100602 | 235 ms |
| A2 run 07 / …006 | 02:52:14.039984 | 02:52:14.039690 / 1365516950 | 02:52:14.244895 | 02:52:14.244952 (+57 μs) | 02:52:14.245452 | 02:52:14.266919 | 227 ms |

Pola ini mendukung inferensi bahwa pesan PDU berikutnya tertahan di jalur gNB/SCTP sampai SACK untuk DATA terdahulu tiba. Setelah SACK, gNB langsung mengirim DATA berikutnya, AMF mencatat konteks DNN hampir seketika, lalu sisa proses sampai PDU Accept sekitar 22–32 ms. Dengan kata lain, jeda 203–205 ms menjelaskan hampir seluruh kelebihan latency pada dua kasus tersebut. Jejak syscall menunjukkan AMF menerima 21 byte pada awal interval, lalu `recvmsg` berikutnya kembali 203–205 ms kemudian bertepatan dengan SACK; CPU scheduler tidak menahan proses selama interval itu.

Batasnya: snap length packet capture 256 byte, sehingga payload NGAP tidak didekode untuk memastikan procedure pada setiap TSN secara langsung. Pencocokan per-UE menggunakan timestamp log UE, urutan DATA/SACK, dan log AMF. Karena itu, kesimpulan tentang penahanan pesan di jalur gNB/SCTP adalah inferensi yang sangat kuat dari timeline reversibel, bukan bukti inspeksi payload penuh.

## Pemeriksaan faktor alternatif

- **CPU scheduling AMF:** pada dua spike A2, jeda wakeup-to-dispatch maksimum hanya 5–8 μs dan CPU AMF yang terjadwal selama interval sekitar 1.1–1.4 ms. Tidak ditemukan antrean runnable mendekati 200 ms. Kampanye scheduler sebelumnya juga menunjukkan maksimum sekitar 56 μs.
- **CPU throttling/quota:** tidak ada kenaikan `nr_throttled` atau `throttled_usec` pada 750 observasi container dari tiga blok; tidak ada kesalahan pembacaan cgroup. AMF memakai `cpu.max=max 100000`; sidecar Envoy memakai batas dua CPU tetapi tidak mengalami throttling selama run.
- **Restart/error Kubernetes:** tidak ada restart baru selama kampanye; semua run 8/8 berhasil. AMF restart count tetap 5 (jumlah yang sudah ada sebelum eksperimen). gNB tetap aktif dan asosiasi SCTP/NG Setup terjaga.
- **Registration:** tidak mengikuti pola spike. Registration p95 berada pada 130–142 ms di ketiga blok, sedangkan spike berada pada metrik PDU.

Dengan bukti ini, CPU scheduling starvation dan CPU quota tidak didukung sebagai penyebab spike pada kejadian yang tertangkap. Hasil paling kuat menunjuk ke delayed SACK SCTP sebagai pemicu jeda transport; interaksi tepat yang membuat jeda itu merambat ke keberhasilan PDU UE belum sepenuhnya ditunjukkan.

## Hubungan dengan implementasi

Kode Open5GS v2.7.0 menginisialisasi `spp_sackdelay` sebesar 200 ms dan meneruskan parameter peer-address SCTP melalui `setsockopt` saat menyiapkan socket. Ini cocok dengan nilai socket yang dibaca langsung dan interval packet capture. UAPI Linux mendefinisikan `SCTP_DELAYED_SACK` sebagai opsi untuk mengatur waktu/frekuensi delayed SACK; RFC 4960 juga membahas batas pengiriman SACK tertunda. Sumber primer: [Open5GS socket defaults](https://raw.githubusercontent.com/open5gs/open5gs/v2.7.0/lib/core/ogs-sockopt.c), [Open5GS SCTP socket setup](https://raw.githubusercontent.com/open5gs/open5gs/v2.7.0/lib/sctp/ogs-lksctp.c), [Linux v6.8 SCTP UAPI](https://raw.githubusercontent.com/torvalds/linux/v6.8/include/uapi/linux/sctp.h), dan [RFC 4960 §6.2](https://www.rfc-editor.org/rfc/rfc4960.html#section-6.2).

Nilai 20 ms dipasang sementara pada socket aktif untuk eksperimen dan telah dipulihkan menjadi 200 ms. Ini bukan perubahan permanen atau rekomendasi nilai produksi. Untuk validasi konfigurasi yang dapat direproduksi, tahap selanjutnya adalah membuat varian Open5GS eksplisit dengan `spp_sackdelay` lebih rendah, memulai ulang hanya pod AMF/gNB secara terkendali, lalu mengulang blok pendek A–B–A dengan capture yang sama.

## Kesimpulan

Eksperimen berhasil mengisolasi penyebab utama tail sekitar 200 ms dengan intervensi reversibel: pada socket AMF–gNB, 200 ms menghasilkan DATA→SACK sekitar 207 ms; 20 ms membatasi DATA→SACK sekitar 21 ms dan menghilangkan PDU ≥200 ms pada 80 UE; pemulihan 200 ms mengembalikan ekor SACK dan dua PDU spike yang masing-masing cocok dengan gap 203–205 ms. Temuan ini kuat sebagai bukti bahwa delayed SACK adalah **pemicu kausal** spike pada testbed tersebut. Namun, angka kemunculan PDU spike berubah antarblok 200 ms (5/80 lalu 2/80), sehingga timer tidak sendirian menentukan kapan tail terlihat di metrik aplikasi.

Untuk skripsi, simpulan yang aman adalah: *“Intervensi pada delayed-SACK SCTP AMF–gNB menunjukkan penurunan tail packet-level dari sekitar 207 ms menjadi sekitar 21 ms. Pada blok 20 ms tidak ditemukan PDU latency ≥200 ms; setelah nilai 200 ms dipulihkan, dua kejadian PDU sekitar 227–235 ms kembali muncul dan berkorespondensi dengan DATA→SACK 203–205 ms. Hasil ini mendukung delayed SACK sebagai pemicu utama tail, sementara propagasi ke latency PDU bersifat intermiten.”*

## Lokasi artefak

Semua berkas berikut berada dalam folder eksperimen baru `results/causal_trace_sctp_socket_delay_20261020/`; data kampanye sebelumnya tidak ditimpa.

- `campaign_8ue_mtls_20ms_retry01/`: data mentah 20 ms, 10 run; pcap, `perf.data`, hasil `perf script`, log UE/Envoy, resource, cgroup, preflight, pemulihan, dan bukti readback socket.
- `campaign_8ue_mtls_200ms_reversal/`: data mentah pembalikan 200 ms, 10 run; pcap, scheduler/syscall trace, log AMF/gNB/UE/Envoy, resource, cgroup, korelasi spike, preflight, dan pemulihan.
- `campaign_8ue_mtls_20ms/`: percobaan preflight yang gagal sebelum pengukuran; disimpan untuk audit dan tidak dihitung sebagai run.
- `run_level_latency_comparison.csv`: ringkasan tiap run pada ketiga blok.
- `sctp_data_sack_by_packet.csv` dan `sctp_data_sack_by_run.csv`: hasil parsing packet capture.
- `spike_pdu_sack_timeline.csv` dan `spike_packet_timing_excerpt.txt`: timeline terperinci dari dua spike pembalikan.
- `intervention_analysis.json`: statistik lengkap dan interval bootstrap run-level.
- `analyze_sctp_delay_intervention.py`: skrip analisis yang menghasilkan tabel dan JSON tersebut.
- `socket_intervention.json`, `socket_restore.json`, `socket_after_all_campaigns.json`: nilai opsi socket sebelum, selama, dan setelah eksperimen.
- `final_pod_status.txt`, `final_ue_deployment.yaml`, `final_amf_sctp_state.txt`, dan `final_verification.json`: keadaan cluster, dua UE pemulihan, dan socket setelah eksperimen.
