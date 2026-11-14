# Investigasi penyebab spike latency sekitar 200 ms

**Tanggal:** 20 Oktober 2026  
**Lingkungan:** on-premises, k3s, Open5GS 2.7.0, UERANSIM 3.2.6, Istio 1.24.2  
**Tujuan:** memeriksa hubungan spike PDU dengan delayed SACK SCTP pada AMF dan menguji perubahan timer.

## Kesimpulan teknis

Jeda sekitar 200 ms terlokalisasi kuat di sisi AMF pada jalur penerimaan NGAP/SCTP. Dalam tiga spike pada pengujian dengan nilai namespace 20 ms, satu paket DATA dari gNB tiba di AMF, lalu SACK untuk DATA yang sama baru keluar 205–207 ms kemudian. Log AMF mencatat Registration Complete sekitar 0,3 ms setelah SACK. Latency PDU UE pada kejadian itu 229–236 ms.

Penelusuran source menjelaskan mengapa perubahan sysctl ke 20 ms tidak mengubah pola. Open5GS v2.7.0 menginisialisasi spp_sackdelay sebesar 200 ms lalu menerapkannya secara eksplisit pada socket SCTP ketika membuat socket server AMF. Karena itu, nilai sysctl namespace saja tidak mengendalikan nilai efektif socket. Dokumentasi Linux menjelaskan sack_timeout sebagai nilai default; source Linux menunjukkan SACK timer memakai sackdelay transport/asosiasi saat SACK belum perlu dikirim segera. Rujukan: [Open5GS default socket options](https://raw.githubusercontent.com/open5gs/open5gs/v2.7.0/lib/core/ogs-sockopt.c), [Open5GS SCTP socket setup](https://raw.githubusercontent.com/open5gs/open5gs/v2.7.0/lib/sctp/ogs-lksctp.c), [Linux SCTP state machine](https://raw.githubusercontent.com/torvalds/linux/v6.8/net/sctp/sm_sideeffect.c), [dokumentasi Linux SCTP sysctl](https://docs.kernel.org/6.8/networking/ip-sysctl.html).

Interpretasi terkuat adalah socket NGAP Open5GS memakai delayed-SACK 200 ms dan sebagian DATA berakhir menunggu batas timer itu. Pada kejadian yang sama, AMF mencatat Registration Complete tepat setelah SACK. Ini menjelaskan skala serta lokasi spike dengan kuat. Data belum membuktikan timer SACK sendirian menahan pemrosesan aplikasi; scheduling atau event loop AMF bisa berjalan bersamaan. Jadi ini mekanisme utama yang sangat didukung bukti, bukan bukti bahwa faktor lain mustahil.

## Bukti eksperimen

Pada follow-up sebelumnya, 10 run mTLS permissive dengan 8 UE menghasilkan dua spike PDU sebesar 227 ms. Capture menunjukkan DATA gNB→AMF tiba 13–15 µs setelah dikirim gNB, sedangkan SACK untuk DATA yang sama keluar 200,7–203,1 ms kemudian. Log AMF Registration Complete muncul setelah SACK. Rincian ada di [laporan follow-up sebelumnya](causal_trace_followup_20261020.md).

Pengujian timer 20 ms dilakukan pada mTLS permissive, 8 UE, 10 run. Nilai net.sctp.sack_timeout=20 diterapkan di network namespace AMF sebelum proses open5gs-amfd dibuat ulang dan dibaca kembali sebagai 20 ms setelah proses mulai. Timer host tetap 200 ms. Capture SCTP aktif sebelum attach.

Semua attach berhasil (80/80 UE), tanpa restart pod UE. Tiga UE mengalami latency PDU di atas 200 ms:

| Run / IMSI | PDU UE | DATA tiba di AMF | SACK keluar AMF | Jeda DATA→SACK | Log Registration Complete |
|---|---:|---|---|---:|---|
| 3 / …000005 | 229 ms | 09:11:17.143462, TSN 2401248988 | 09:11:17.348892 | 205,430 ms | 09:11:17.349178 |
| 4 / …000001 | 236 ms | 09:11:21.205646, TSN 2401249038 | 09:11:21.412892 | 207,246 ms | 09:11:21.413181 |
| 6 / …000004 | 232 ms | 09:11:35.461894, TSN 2401249204 | 09:11:35.668899 | 207,005 ms | 09:11:35.669214 |

Waktu capture di tabel UTC+7. TSN mengaitkan DATA dan SACK pada asosiasi yang sama. Pada setiap kejadian, UE sudah mencatat Registration berhasil sebelum PDU Session Establishment Request. AMF mencatat Registration Complete setelah jeda 205–207 ms, dan UE menerima PDU Session Accept sekitar 23–29 ms kemudian. Dengan demikian, bagian terbesar tail muncul sebelum tahap AMF tersebut selesai.

### Perbandingan deskriptif

Statistik berikut dihitung dari median latency UE per run untuk 10 run. P95 adalah persentil linear dari sepuluh median-run; SD adalah simpangan baku sampel lintas-run. Ini deskriptif, bukan uji signifikansi. Kampanye berjalan pada waktu berbeda, jadi perbedaan angka bukan efek kausal timer.

| Kampanye 8 UE, mTLS permissive | Attach berhasil | Spike PDU ≥200 ms | Median PDU lintas run | P95 median-run PDU | SD median-run PDU | Median total attach | P95 median-run total | SD median-run total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Timer default 200 ms, follow-up sebelumnya | 80/80 | 2 | 43,75 ms | 50,38 ms | 4,66 ms | 142,00 ms | 187,30 ms | 22,81 ms |
| Sysctl namespace 20 ms, AMF listener dibuat ulang | 80/80 | 3 | 38,00 ms | 48,52 ms | 6,62 ms | 126,25 ms | 138,93 ms | 13,92 ms |

Pusat distribusi pada kampanye 20 ms lebih rendah, tetapi jumlah spike tidak turun dan simpangan baku median PDU lebih tinggi. Karena setting socket Open5GS tetap 200 ms, ini bukan perbandingan efektif antara socket timer 200 dan 20 ms. Hasilnya menunjukkan menurunkan sysctl namespace saja tidak menghilangkan tail; bukan bukti bahwa timer socket 20 ms tidak akan berpengaruh.

CSV, pcap, dan log mentah berada di [folder hasil timer SCTP](../results/causal_trace_sctp_timer_20261020/). Ringkasan terstruktur ada di timer_comparison_summary.csv dan sack_spike_timeline.csv.

## Mengapa sysctl 20 ms tidak mengubah hasil

Source Open5GS v2.7.0 menunjukkan urutan berikut:

1. ogs_sockopt_init() mengisi spp_sackdelay dengan 200 ms.
2. ogs_sctp_server() membuat socket dan memanggil ogs_sctp_peer_addr_params().
3. Fungsi tersebut menyalin nilai spp_sackdelay ke struktur socket SCTP dan menerapkannya dengan setsockopt().

Jadi, perubahan sysctl ke 20 ms tidak mengubah nilai yang Open5GS pasang eksplisit pada socket AMF. Ini konsisten dengan SACK yang masih tertunda 205–207 ms. Namun, kesamaan waktu tersebut belum membuktikan bahwa delayed-SACK sendirian menahan event loop aplikasi.

## Percobaan gagal dan pemulihan

Satu percobaan otomatisasi sebelumnya gagal me-restart proses AMF sesuai urutan dan menghasilkan nol run terukur. Pergantian gNB sempat membuat pod UE memakai alamat gNB lama; pod UE lalu dibuat ulang. Percobaan tersebut tidak dimasukkan ke analisis latency.

Setelah uji valid, timer AMF dan host dikembalikan ke 200 ms, proses AMF dibuat ulang dengan konfigurasi awal, gNB dan UE dihubungkan kembali, deployment UE dikembalikan ke ue -n 2, dan attach pemulihan berhasil 2/2. Semua pod Ready/Running, Istio tetap PERMISSIVE, k3s aktif, dan tidak ada capture yang tertinggal. Snapshot pemulihan ada di attempt6_verified_listener_timer/final_restore.json dan status.json.

Data eksperimen lama tidak ditimpa. Artefak baru disimpan terpisah.

## Jawaban teknis dan batas bukti

Faktor paling spesifik yang ditemukan adalah konfigurasi delayed-SACK 200 ms pada socket SCTP AMF Open5GS. Tiga spike baru menunjukkan DATA gNB→AMF tidak memperoleh SACK selama 205–207 ms; AMF mencatat Registration Complete tepat sesudahnya, lalu PDU selesai beberapa puluh milidetik kemudian. Source Open5GS mengonfirmasi delay 200 ms dipasang eksplisit per socket. Ini lebih kuat daripada dugaan yang hanya melihat default kernel.

Pengukuran belum membuktikan timer itu sendiri menahan event loop AMF. Pengujian kausal lanjutan yang tepat adalah membangun salinan sementara Open5GS dengan spp_sackdelay yang benar-benar diturunkan, lalu mengulang 8 UE mTLS permissive sambil merekam pcap dan log AMF. Jika latency tail dan jeda DATA→SACK turun bersama, kausalitas mendapat dukungan langsung. Jika SACK berubah tetapi jeda aplikasi tetap, periksa scheduling atau event loop AMF. Catat perubahan socket sebagai konfigurasi terpisah dan jangan campur dengan eksperimen utama.

## Referensi teknis

- Linux Kernel, [IP Sysctl: SCTP sack_timeout](https://docs.kernel.org/6.8/networking/ip-sysctl.html).
- Linux Kernel v6.8, [SCTP SACK generation and timer](https://raw.githubusercontent.com/torvalds/linux/v6.8/net/sctp/sm_sideeffect.c).
- Open5GS v2.7.0, [default socket options including 200 ms spp_sackdelay](https://raw.githubusercontent.com/open5gs/open5gs/v2.7.0/lib/core/ogs-sockopt.c).
- Open5GS v2.7.0, [SCTP peer-address socket option application](https://raw.githubusercontent.com/open5gs/open5gs/v2.7.0/lib/sctp/ogs-lksctp.c).

