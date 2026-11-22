# Tindak lanjut kausal: spike SCTP saat 8 UE

**Tanggal:** 20 Oktober 2026  
**Hasil:** dua spike tambahan berhasil ditangkap dengan capture terpisah di network namespace gNB dan AMF. UE deployment dan konfigurasi akhir sudah dipulihkan.

## Tujuan dan metode

Tindak lanjut ini mencari lokasi jeda secara lebih tepat tanpa mengubah parameter SCTP atau konfigurasi network function. Dalam kondisi Istio mTLS `PERMISSIVE`, jumlah UE sementara dinaikkan dari 2 menjadi 8. Capture dimulai sebelum pengujian di network namespace gNB dan AMF; setelah 10 run jumlah UE dikembalikan ke 2 dan dilakukan attach pemulihan.

Sepuluh run menghasilkan 80/80 UE attach berhasil. Dua UE mengalami PDU latency 227 ms, satu pada run 8 dan satu pada run 9. Delapan run lain tidak memiliki spike ≥200 ms. Tidak ada restart pod UE pada run terukur. Tidak ada service host yang dihentikan; kernel, CPU governor, affinity/isolation, dan sysctl SCTP tidak diubah. `net.sctp.sack_timeout` tetap 200 ms di host dan di namespace AMF.

Statistik latency tambahan dihitung dengan unit run: median UE dalam setiap run, kemudian ringkasan dari 10 median run. Untuk Registration, median 94.25 ms, p95 lintas-run 137.33 ms, SD 22.67 ms (CV 22.69%). Untuk PDU, median 43.75 ms, p95 50.38 ms, SD 4.66 ms (CV 10.64%). Untuk total attach, median 142.00 ms, p95 187.30 ms, SD 22.81 ms (CV 15.46%). Dua spike UE-level ada di run 8 dan 9; median PDU per-run tidak menampakkan besar tail 227 ms, sehingga timeline packet-level tetap dibutuhkan.

## Bukti packet-level

Untuk kedua kejadian, DATA SCTP dari gNB tercatat keluar dan tiba di namespace AMF hanya 13–15 mikrodetik kemudian. Namun SACK kumulatif AMF untuk TSN yang sama baru keluar sekitar 201–203 ms setelah DATA diterima. Log AMF `Registration complete` muncul sekitar 0,3 ms setelah SACK. Perkiraan jeda SACK menjelaskan sekitar 88–90% dari PDU latency UE yang terukur.

| Run / IMSI | UE PDU latency | SCTP DATA keluar gNB | DATA tiba AMF | SACK keluar AMF | Registration complete AMF |
|---|---:|---|---|---|---|
| 8 / `…000006` | 227 ms | 01:45:51.129745Z, TSN 471417527 | 01:45:51.129760Z | 01:45:51.332903Z; +203.143 ms | 01:45:51.333227Z |
| 9 / `…000004` | 227 ms | 01:45:57.980189Z, TSN 471417599 | 01:45:57.980202Z | 01:45:58.180895Z; +200.693 ms | 01:45:58.181224Z |

Capture di gNB juga melihat SACK kembali sekitar 29–31 mikrodetik setelah SACK keluar dari AMF. Jadi penundaan tidak terjadi pada perjalanan jaringan gNB→AMF maupun AMF→gNB yang tertangkap; jeda berada setelah DATA mencapai sisi AMF dan sebelum AMF mengirim SACK serta mencatat penyelesaian Registration. Ini mempersempit lokasi menjadi jalur penerimaan SCTP/pemrosesan AMF.

Pcap memakai SCTP/NGAP, tetapi paket belum didekode sebagai ASN.1 NGAP. Karena itu pencocokan pesan spesifik dilakukan berdasarkan TSN, urutan timestamp, IMSI pada log UE, dan log AMF yang berdekatan; laporan ini tidak mengklaim hasil dekode isi paket.

## Uji pembanding SCTP terisolasi

Untuk menguji apakah angka timer 200 ms saja otomatis membuat jeda tersebut, saya menjalankan probe SCTP kecil dalam network namespace Linux yang baru dan terisolasi. Nilai `net.sctp.sack_timeout` pada namespace uji dibandingkan pada 200 ms dan 20 ms; nilai namespace host tetap tidak berubah. Pada setiap nilai dikirim satu DATA pada 8 asosiasi baru.

| Timer namespace uji | DATA diterima aplikasi | Sampel DATA→SACK |
|---:|---:|---:|
| 200 ms | 8/8 | 37–80 µs |
| 20 ms | 8/8 | 40–85 µs |

Probe ini **tidak mereproduksi** jeda 200 ms: SACK muncul cepat untuk kedua nilai. Jadi nilai sysctl 200 ms sendiri tidak cukup untuk menjelaskan semua situasi. Perilaku pada asosiasi Open5GS/gNB, kondisi paket di sekitar Registration, atau interaksi timer dan pemrosesan AMF perlu dibedakan. Uji sintetis ini bukan representasi lengkap testbed 5G Core.

Di namespace AMF, endpoint SCTP kernel terlihat pada `/proc/net/sctp/assocs` dengan AMF `10.42.0.235:38412` dan peer gNB `10.42.0.236`; `/proc/net/sctp/snmp` menampilkan `SctpDelaySackExpireds=130` saat diperiksa setelah kampanye. Nilai ini adalah counter kumulatif sejak namespace/proses berjalan, bukan counter per-run; ia mendukung bahwa timer delayed-SACK pernah kedaluwarsa tetapi tidak dapat mengaitkan sendiri kedaluwarsa tertentu dengan dua spike. Implementasi Open5GS Linux SCTP menggunakan socket `IPPROTO_SCTP` [kode Open5GS v2.7.0](https://raw.githubusercontent.com/open5gs/open5gs/v2.7.0/lib/sctp/ogs-lksctp.c). Dokumentasi kernel menyebut default `sack_timeout` 200 ms [dokumentasi Linux 6.8](https://docs.kernel.org/6.8/networking/ip-sysctl.html), dan RFC SCTP merekomendasikan SACK dalam batas 200 ms pada kondisi DATA belum diakui [RFC 4960 §6.2](https://www.rfc-editor.org/rfc/rfc4960.html#section-6.2).

## Kesimpulan yang didukung bukti

Temuan sekarang lebih spesifik daripada laporan awal: **dua spike 227 ms terlokalisasi ke jeda di sisi penerima AMF setelah DATA SCTP tiba dan sebelum SACK/penanganan Registration terlihat di log**. Jeda SACK sekitar 200 ms pada TSN yang sama, kesesuaian dengan timer kernel 200 ms, dan counter delayed-SACK membuat timer/penanganan SCTP AMF sebagai mekanisme yang kuat untuk diuji lebih lanjut.

Namun, ini belum membuktikan bahwa timer delayed-SACK sendirian menyebabkan latency PDU. Probe SCTP minimal tidak mereproduksi perilaku itu, dan belum ada trace langsung terhadap callback timer pada asosiasi AMF yang sama atau intervensi terkontrol pada socket/namespace AMF. Kesimpulan skripsi yang aman adalah “jeda terlokalisasi pada sisi AMF dan bertepatan dengan penundaan SACK SCTP sekitar 200 ms”; jangan menulis “akar masalah pasti adalah timer delayed-SACK.”

Uji berikutnya yang benar-benar dapat membedakan sebab memerlukan trace kernel yang mengaitkan kedaluwarsa timer ke asosiasi AMF tertentu, atau eksperimen terkontrol pada salinan terisolasi dari deployment AMF/gNB. Saya tidak mengubah timer pada testbed utama, karena itu akan mengubah variabel sistem eksperimen.

## Pemulihan dan artefak

Setelah pengukuran deployment UE kembali ke `ue -n 2`; attach pemulihan berhasil. Semua pod aktif tetap Running dan Istio `PERMISSIVE`. Tidak ada tcpdump yang tertinggal berjalan.

Artefak tambahan ada di [`results/causal_trace_causal_followup_20261020`](../results/causal_trace_causal_followup_20261020/): pcap AMF/gNB per-namespace, log UE/gNB/AMF, CSV hasil 10 run, timeline paket presisi mikrodetik, dan probe SCTP terisolasi beserta input mentahnya.

## Addendum — uji timer SCTP, 20 Oktober 2026

Tindak lanjut terpisah menguji 10 run tambahan pada 8 UE mTLS permissive setelah `net.sctp.sack_timeout` di namespace AMF disetel 20 ms dan daemon AMF dibuat ulang. Attach berhasil 80/80; tiga spike 229–236 ms tetap muncul. Dalam ketiganya, SACK untuk DATA gNB→AMF keluar 205–207 ms sesudah paket tiba dan log AMF Registration Complete muncul sekitar 0,3 ms setelah SACK.

Penelusuran source Open5GS v2.7.0 menemukan konfigurasi socket eksplisit `spp_sackdelay=200` ms. Karena itu sysctl namespace 20 ms tidak mengubah parameter efektif yang diterapkan Open5GS pada socket AMF. Ini mendukung delayed-SACK 200 ms sebagai mekanisme utama, tetapi belum membuktikan timer sendirian menahan pemrosesan aplikasi AMF. Rincian statistik, packet timeline, keterbatasan, dan pemulihan ada di [laporan intervensi timer](causal_trace_timer_intervention_20261020.md) dan folder [artefak timer](../results/causal_trace_sctp_timer_20261020/).
