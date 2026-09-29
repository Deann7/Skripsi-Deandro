# Korelasi jejak lonjakan PDU (29 September 2026)

## Hasil utama

Saya mencocokkan timestamp UE dengan log AMF, SMF, UPF dan gNB untuk dua run yang memuat spike PDU pada lebih dari satu UE: baseline 2 UE run 10 dan SBI mTLS PERMISSIVE 8 UE run 9. Pada keempat UE yang ditelusuri, selang sekitar 201–208 ms berada antara log UE `Sending Registration Complete` dan log AMF `Registration complete`. Setelah AMF mencatat pesan itu, log pembentukan sesi SMF/UPF dan penerimaan PDU Accept di UE hanya memerlukan sekitar 10–27 ms.

Pola ini merevisi pelokalisasian awal yang hanya menyebut “tahap PDU”: waktu yang dihitung sebagai PDU latency mencakup periode ketika UE sudah mencatat pengiriman Registration Complete tetapi AMF belum mencatat penerimaannya. Jadi bukti terbaru mempersempit bagian lambat ke jalur Registration Complete di control plane UE–gNB–AMF, bukan lama pemrosesan SMF/UPF atau panggilan SBI setelah AMF menerima pesan tersebut.

## Timeline kasus

Timestamp di bawah memakai jam internal log UERANSIM dan Open5GS (UTC); resolusinya satu milidetik. Selisih dihitung dari timestamp yang tercetak, sehingga ada pembulatan sampai sekitar 1 ms.

| Kondisi/run/UE | UE kirim Registration Complete dan PDU Request | AMF catat Registration Complete | SMF membuat sesi | UE terima PDU Accept | Jeda UE→AMF | Sisa setelah AMF |
|---|---:|---:|---:|---:|---:|---:|
| Baseline, 2 UE, run 10, IMSI `…002` | 12:23:28.838 | 12:23:29.046 | 12:23:29.048* | 12:23:29.057 | 208 ms | 11 ms |
| Baseline, 2 UE, run 10, IMSI `…001` | 12:23:31.341 | 12:23:31.543 | 12:23:31.545* | 12:23:31.554 | 202 ms | 11 ms |
| mTLS permissive, 8 UE, run 9, IMSI `…001` | 12:35:59.471 | 12:35:59.679 | 12:35:59.682 | 12:35:59.706 | 208 ms | 27 ms |
| mTLS permissive, 8 UE, run 9, IMSI `…004` | 12:36:01.885 | 12:36:02.086 | 12:36:02.089 | 12:36:02.111 | 201 ms | 25 ms |

`*` Untuk baseline, waktu pembuatan sesi diperkirakan dari urutan log AMF/SMF; data log tersimpan menunjukkan IP SMF dialokasikan pada 12:23:29.054 untuk IMSI `…002` dan 12:23:31.551 untuk IMSI `…001`. PDU latency CSV masing-masing 219, 213, 219, dan 226 ms.

Dalam kasus mTLS, Envoy juga menunjukkan panggilan kebijakan PCF berstatus sukses dengan durasi sekitar 4–13 ms pada window yang sama. Catatan Envoy aggregate tersebut tidak membawa IMSI UE secara konsisten, jadi ia mendukung bahwa panggilan SBI yang tercatat tidak berlangsung selama ~200 ms, tetapi tidak membuktikan setiap request milik UE tertentu. Log AMF/SMF/UPF sendiri menunjukkan kelanjutan proses dalam puluhan milidetik.

Kedua pod UE baru tercatat `Running`, `Ready`, restartCount 0; event dalam window adalah lifecycle normal `Scheduled/Pulled/Created/Started`, tanpa retry atau restart yang tercatat. Spike juga tampak pada baseline tanpa sidecar dan pada mTLS permissive. Maka sidecar/mTLS bukan penjelasan yang cocok untuk jeda ~200 ms yang sama pada dua kondisi tersebut.

## Seberapa pasti akar penyebabnya?

**Yang telah terlokalisasi dengan bukti:** keterlambatan tampak sebelum AMF mencatat Registration Complete. Setelah AMF melanjutkan ke pembentukan sesi, AMF/SMF/UPF menyelesaikan tahap yang tercatat dengan cepat. Ini bukan bukti bahwa seluruh 200 ms berada di satu link atau satu proses.

**Yang belum dapat dipastikan:** apakah pesan tertahan di UERANSIM UE, antrean/jadwal proses gNB, pengantaran NGAP/NAS gNB→AMF, penjadwalan AMF, atau perbedaan waktu/logging. Pesan UE “Sending Registration Complete” menunjukkan UE mengeluarkan pesan menurut log aplikasinya; itu tidak membuktikan kapan pesan masuk ke gNB atau AMF. Log gNB tersimpan tidak memberi pasangan timestamp NAS/NGAP per IMSI yang cukup rinci untuk membedakan komponen tersebut. Pengukuran CPU juga hanya beberapa snapshot per run, sehingga tidak meniadakan spike singkat.

Jadi akar sebab fisiknya belum bisa diklaim “pasti”. Langkah trace tambahan telah merekam N2/SCTP di gNB dan AMF saat attach sukses, tetapi spike lama tidak muncul dalam window capture tersebut. Karena itu trace valid ini menjadi pembanding normal, belum menangkap kejadian yang perlu dipecah hop demi hop. Untuk menetapkan akar sebab, perlu menangkap kejadian lambat itu sendiri sambil memasangkan timestamp pesan UE→gNB→AMF dan memperhatikan retransmisi/penjadwalan pada window yang sama. Mengulang statistik saja tanpa menangkap kejadian lambat tidak akan mengubah temuan ini menjadi sebab pasti.

Saya tidak mengubah level logger NF. Capture dilakukan menggunakan helper sementara pada network namespace gNB dan AMF; helper dibersihkan dengan mengganti pod, lalu konfigurasi mTLS permissive dan 2 UE dipulihkan. Trace sinkron yang berhasil mencakup attach 2 UE dan dua run diagnostik 8 UE (18/18 UE sukses); PDU latency masing-masing 45 ms untuk 2 UE, 31–59 ms untuk run 8 UE pertama, dan 22–50 ms untuk run 8 UE kedua. Spike >=200 ms tidak muncul. Pada 18 pasangan log normal, selang dari UE mencatat `Sending Registration Complete` sampai AMF mencatat `Registration complete` adalah 0.673–22.929 ms; pada empat contoh lama dengan spike, selangnya 201–208 ms. Selang ini melokalisasi komponen waktu tambahan ke sebelum AMF memproses Registration Complete, tetapi belum menentukan hop penyebabnya karena spike tersebut tidak muncul saat capture protokol aktif.

## Sumber data

- UE: `results/load_sweep_diagnostic_logs/{baseline_no_mtls/ue2_run10,sbi_mtls_permissive/ue8_run09}.log`
- NF/gNB: `results/load_sweep_diagnostic_core_logs/{baseline_no_mtls/ue2_run10,sbi_mtls_permissive/ue8_run09}/`
- Envoy: `results/load_sweep_diagnostic_envoy_logs/sbi_mtls_permissive_ue8_*.log`
- Nilai latency/pod/event: `results/load_sweep_diagnostic_raw_20260929-191449.csv` dan `results/load_sweep_diagnostic_runs_20260929-191449.csv`

## Tindak lanjut trace paket dan pemulihan cluster

Pada tindak lanjut 29 September, saya mencoba mencatat SCTP/NGAP pada interface gNB dan AMF sambil menjalankan attach satu UE dalam kondisi mTLS PERMISSIVE. Kedua percobaan attach trace gagal sebelum Registration: log gNB menunjukkan `AMF selection ... failed`, sedangkan UERANSIM mengulang NAS timer T3510/T3511. Trace paket yang terekam berisi UDP simulasi UE–gNB, tetapi **0 paket SCTP port 38412**; capture dimulai setelah asosiasi NGAP sudah putus. Karena tidak ada attach berhasil dalam window capture, file PCAP itu tidak bisa menjelaskan jeda PDU sebelumnya dan tidak diperlakukan sebagai pengukuran.

Gangguan terpisah yang terlihat jelas saat pemulihan: setelah restart berurutan, gNB mencatat NG Setup sukses pada **13:59:05.238 UTC**, lalu asosiasi SCTP berakhir pada **13:59:32.690 UTC** (27.452 detik kemudian). Pola berulang setelah restart berikutnya: NG Setup sukses **14:09:05.827 UTC**, asosiasi berakhir **14:09:33.145 UTC** (27.318 detik kemudian). Setelah asosiasi berakhir, UE mendapat `AMF selection ... failed`; pod UE tidak restart. Log UERANSIM menyebut asosiasi diterminasi tetapi tidak mencatat alasan peer/protokol yang memadai. Ini menunjukkan perilaku sistem lain yang nyata saat masa pemulihan, tetapi **tidak membuktikan penyebab spike PDU pada run attach sukses**: asosiasi tersebut sudah putus sebelum attach trace mulai.

Setelah AMF dan gNB direstart berurutan, NG Setup terbentuk kembali. Verifikasi fungsional dua UE berhasil (Registration/PDU/total: UE1 70/50/120 ms; UE2 96/41/137 ms). Angka ini disimpan hanya sebagai verifikasi pemulihan, **bukan** ditambahkan ke load sweep atau dipakai untuk mengubah ringkasan statistik. Kondisi akhir sudah dikembalikan ke 2 UE, AMF dan gNB Ready, mTLS tetap PERMISSIVE, dan ephemeral capture containers sudah hilang. Artefak kegagalan serta log verifikasi ada di `results/pdu_packet_trace_20260929-135352/`, `results/pdu_packet_trace_recovered_20260929-140123/`, `results/pdu_trace_recovery_validation_20260929-140828/`, dan `results/pdu_trace_recovery_successful_20260929-1413/`.

PCAP normal menunjukkan pertukaran SCTP/NGAP saat attach berhasil; artefak ada di `results/pdu_live_packet_trace_20260929-141941/` dan `results/pdu_live_packet_trace_ue8_final_20260929-142423/`. CSV pencocokan 18 UE ada di `results/pdu_live_packet_trace_timing_correlation.csv`; trace 8 UE pertama ada di `results/pdu_live_packet_trace_ue8_20260929-142039/`. Dua capture awal yang gagal tetap disimpan sebagai catatan gangguan asosiasi, bukan bukti penyebab spike. Verifikasi akhir berhasil dengan 2 UE (Registration/PDU/total: UE1 135/48/183 ms; UE2 104/56/160 ms), dan pod AMF/gNB serta UE Ready, PeerAuthentication tetap PERMISSIVE, tanpa ephemeral container.

Gangguan asosiasi yang ditemukan saat restart tetap memerlukan trace tersendiri jika ingin mengetahui pihak yang mengirim SCTP SHUTDOWN: capture harus dimulai sebelum asosiasi dibangun ulang dan dipertahankan melewati sekitar 30 detik, lalu arah SHUTDOWN/ABORT dicocokkan dengan log AMF. Itu perilaku terpisah dari spike attach sukses dan tidak boleh dipakai untuk menjelaskan spike tersebut.
