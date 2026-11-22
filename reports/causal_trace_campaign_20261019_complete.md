# Laporan kampanye pelacakan variasi latency 5G Core

**Tanggal:** 19 Oktober 2026  
**Lingkungan:** bare-metal Ubuntu dual-boot, satu node k3s  
**Status:** kampanye selesai; konfigurasi akhir dipulihkan dan diverifikasi

## 1. Tujuan

Kampanye ini mengulang pengukuran kecil untuk mencari lokasi dan kemungkinan mekanisme spike PDU sekitar 200 ms. Cakupan dibatasi pada 2 UE dan, bila spike belum muncul, 8 UE; kondisi yang dibandingkan adalah baseline tanpa mTLS dan SBI mTLS dengan mode `PERMISSIVE`. Setiap pasangan kondisi-beban ditest 10 run. Fokusnya menghubungkan latency UE dengan log core, trafik SCTP/NGAP, kondisi host, cgroup CPU throttling, dan log Envoy.

## 2. Kondisi host dan pemulihan awal

Mesin ini bare-metal, bukan VM, sehingga snapshot VM tidak tersedia. Sebelum memperbaiki k3s, status node bermasalah karena sertifikat kubelet/token service-account bertanggal masa depan dibanding waktu sistem. Sebelum perubahan, dibuat cadangan logis K3s: backup SQLite memakai online backup SQLite, beserta konfigurasi `/etc/rancher/k3s`, sertifikat server/kubelet, konfigurasi kubelet, token, dan unit service. Cadangan ada di `/var/backups/k3s-causal-repair-20261019-1318`; integritas SQLite diperiksa (`ok`) dan checksum diverifikasi. K3s direstart untuk pemulihan dan pembaruan sertifikat otomatis. Waktu sistem kini tersinkronisasi.

| Item | Kondisi |
|---|---|
| OS / kernel | Ubuntu 22.04.5; Linux `6.8.0-138-generic` |
| CPU / memori | AMD Ryzen 5 5625U, 6 core fisik / 12 logical CPU; RAM sekitar 15 GiB |
| CPU governor | `powersave` |
| Runtime | containerd yang dibundel/dijalankan oleh k3s aktif pada `/run/k3s/containerd/containerd.sock`; tidak ada unit systemd `containerd.service` terpisah |
| Software eksperimen | k3s v1.36.3+k3s1; Open5GS 2.7.0; UERANSIM 3.2.6; Istio 1.24.2 |
| Host noise service | Tidak ada service non-esensial yang dihentikan selama kampanye |

K3s perlu direstart untuk pemulihan. Ini bukan perubahan kernel atau tuning performa. Seluruh perubahan dan proses pemulihan dicatat di artefak kampanye dan backup K3s di atas.

## 3. Service dan perubahan sistem

Tidak ada service non-esensial yang dihentikan. K3s, containerd internal k3s, layanan jaringan, SCTP, monitoring, gNB, UE, dan pod 5G Core tetap berjalan selama pengukuran. K3s sempat direstart sebelum kampanye untuk memperbaiki keadaan sertifikat dan waktu sistem; tidak direstart pada tiap run. Unit `containerd.service` terpisah memang tidak terpasang, tetapi proses containerd internal k3s terpantau aktif.

CPU affinity maupun CPU isolation **tidak diterapkan**. Governor tetap `powersave`. Kernel tidak diganti dan PREEMPT_RT tidak dipasang. Tidak ada perubahan parameter SCTP. Nilai `net.sctp.sack_timeout` yang dibaca setelah kampanye adalah `200` ms.

## 4. Metode pengukuran dan preflight

Pengukuran dilakukan berurutan dalam satu kampanye: baseline 2 UE, mTLS 2 UE, baseline 8 UE, lalu mTLS 8 UE; 10 run untuk tiap kombinasi (40 run total). Pod UE dimulai ulang untuk tiap run, sedangkan cluster tidak direstart. Setiap run memiliki ID bersama, timestamp UTC, log UE dan network function, status/restart count pod, event Kubernetes, snapshot resource, metrik cgroup, dan—untuk run diagnostik—packet capture serta trace kernel.

- Latency Registration, PDU session, dan total attach dihitung per UE. Statistik inferensial/deskriptif utama memakai **run sebagai unit analisis**: median UE per run, kemudian median/p95/SD dari 10 nilai run. P95 within-run dilaporkan terpisah agar tidak tertukar dengan p95 lintas-run.
- CPU/RAM pod dikumpulkan melalui Kubernetes Metrics API setiap sekitar 2 detik; host CPU, iowait, proses runnable, dan PSI disampling sekitar 250 ms.
- Cgroup CPU throttling (`nr_throttled` dan `throttled_usec`) dicatat sebelum/sesudah setiap run.
- `perf` merekam tracepoint scheduler, wakeup, IRQ, softirq, dan migrasi CPU pada sampling sekitar 49 Hz.
- Packet capture dimulai sebelum attach, pada seluruh interface, dengan filter SCTP/38412 (NGAP), TCP/7777, dan UDP simulator yang relevan. Log Envoy dikumpulkan pada kondisi mTLS.

**Preflight akhir:** seluruh pod terpantau Ready/Running, node k3s Ready, mode Istio `PERMISSIVE`, deployment UE kembali ke `ue -n 2`, gNB–AMF SCTP/NG Setup aktif. Setelah pemulihan konfigurasi akhir, uji attach 2 UE berhasil 2/2: Registration 66/92 ms, PDU 47/43 ms, total 113/135 ms. Tidak ada run pengukuran yang gagal attach. Tidak ada restart pod UE pada run terukur. Beberapa pod NF mengalami restart container saat fase pemulihan/startup awal (misalnya PCF dan UDR); ini dicatat dan tidak disamakan dengan restart pod UE selama pengukuran.

## 5. Hasil latency

Semua nilai dalam ms. “Median run” adalah median dari 10 median per-run; p95 dan SD dihitung lintas 10 median per-run. “Median p95 dalam-run” adalah median dari p95 UE yang dihitung terpisah pada tiap run.

| Kondisi | UE | Metrik | Median run | p95 lintas run | SD lintas run | CV | 95% CI median run | Median p95 dalam-run |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| Baseline | 2 | Registration | 27.25 | 29.5 | 1.96 | 7.21% | 25.25–29.00 | 31.5 |
| Baseline | 2 | PDU | 17.75 | 19.5 | 1.27 | 7.19% | 16.50–18.50 | 18.0 |
| Baseline | 2 | Total attach | 44.75 | 48.0 | 2.77 | 6.20% | 42.25–47.50 | 49.0 |
| mTLS permissive | 2 | Registration | 67.50 | 76.0 | 4.35 | 6.29% | 65.00–72.50 | 78.0 |
| mTLS permissive | 2 | PDU | 37.00 | 42.5 | 2.28 | 6.02% | 36.25–39.50 | 38.0 |
| mTLS permissive | 2 | Total attach | 105.50 | 118.0 | 6.12 | 5.72% | 101.50–112.75 | 114.5 |
| Baseline | 8 | Registration | 39.75 | 66.0 | 9.67 | 22.25% | 36.75–48.50 | 59.5 |
| Baseline | 8 | PDU | 22.50 | 26.0 | 3.69 | 17.33% | 17.75–24.50 | 122.0 |
| Baseline | 8 | Total attach | 63.25 | 91.0 | 11.99 | 18.16% | 55.00–74.25 | 161.5 |
| mTLS permissive | 8 | Registration | 91.00 | 103.0 | 7.34 | 8.02% | 85.50–98.50 | 118.0 |
| mTLS permissive | 8 | PDU | 40.50 | 47.5 | 4.35 | 11.08% | 35.50–41.25 | 141.5 |
| mTLS permissive | 8 | Total attach | 128.25 | 147.0 | 9.83 | 7.48% | 122.50–140.50 | 219.0 |

Keberhasilan attach adalah 100% pada semua kondisi: 20/20 UE pada tiap kondisi 2 UE dan 80/80 UE pada tiap kondisi 8 UE. Peningkatan median total attach mTLS terhadap baseline adalah **135.8% pada 2 UE** dan **102.8% pada 8 UE**. Pada 8 UE, median Registration meningkat 128.9%, PDU median meningkat 80.0%. Angka overhead ini membandingkan dua konfigurasi yang tersedia; eksperimen ini tidak memiliki kondisi sidecar-tanpa-mTLS untuk mengisolasi biaya Envoy dari biaya kriptografi.

Perbedaan median PDU dan median p95 dalam-run pada 8 UE sangat besar karena beberapa UE mengalami ekor latency sekitar 200 ms, sementara median run tetap rendah. Karena itu, hanya melaporkan median akan menyembunyikan tail tersebut.

## 6. Resource dan indikasi beban sistem

CPU pod diringkas sebagai rerata sampel `kubectl top` per run lalu rerata lintas run; RAM diringkas dengan cara yang sama. Nilai di bawah adalah mCPU dan MiB; proxy adalah jumlah sidecar Istio yang terukur.

| Kondisi | UE | Open5GS core NF CPU / RAM | Envoy CPU / RAM | MongoDB CPU / RAM | UPF CPU / RAM |
|---|---:|---:|---:|---:|---:|
| Baseline | 2 | 14.5 / 92.0 | — | 123.8 ± 29.4 / 115.3 ± 69.1 | 1 / 17.7 |
| mTLS permissive | 2 | 13.3 ± 1.7 / 91.8 ± 0.9 | 37.9 ± 4.5 / 324.9 ± 1.4 | 113.1 ± 16 / 113.5 ± 47.3 | 1 / 18.0 |
| Baseline | 8 | 30.9 ± 5.5 / 101.8 ± 5.4 | — | 119.8 ± 55.4 / 101.1 ± 62.6 | 1 / 18.9 |
| mTLS permissive | 8 | 25.5 ± 6.6 / 101.2 ± 5.5 | 54.1 ± 10.4 / 331.5 ± 7.4 | 118.9 ± 19.3 / 95.5 ± 60.1 | 1 / 19.7 |

Cgroup throttling yang terukur bertambah nol pada semua container selama seluruh run. Sampel host terdekat dengan spike menunjukkan CPU busy 2.0–33.9%, iowait 0–1.37%, runnable process 1–8, dan tidak menunjukkan saturasi CPU yang konsisten. Ini menurunkan dukungan untuk hipotesis bahwa CPU penuh atau CFS throttling langsung menyebabkan kejadian tersebut; ini tidak meniadakan gangguan host yang sangat singkat di antara interval sampling.

## 7. Pemeriksaan spike PDU ≥200 ms

Ditemukan **11 kejadian UE-level** dalam 20 run 8 UE: 5 dari 10 run baseline dan 5 dari 10 run mTLS. Run mTLS pertama memiliki dua UE spike. Seluruh attach tersebut tetap berhasil. Latency PDU yang terukur berkisar **212–235 ms**. Pada 2 UE tidak ditemukan PDU ≥200 ms.

Pada **10 dari 11 kejadian**, packet capture menunjukkan DATA SCTP gNB→AMF diikuti SACK kumulatif yang mengakui DATA tersebut sekitar **200.5–207.3 ms** kemudian. Log AMF `Registration complete` pada kejadian yang sama muncul sekitar **201–208 ms** setelah request PDU UE dimulai. Satu kejadian baseline berbeda: SACK terhadap DATA yang dipasangkan tiba cepat, tetapi ada celah packet SCTP lain sekitar 204.9 ms pada rentang menunggu PDU. Peristiwa pengecualian ini berarti satu penjelasan tunggal tidak terbukti untuk semua spike.

Kemunculan spike pada baseline dan mTLS menunjukkan spike bukan fenomena yang hanya muncul karena Istio. Nilai sysctl host `net.sctp.sack_timeout=200` ms dan jeda SACK teramati yang berdekatan dengan 200 ms membuat **timer delayed-SACK SCTP sebagai mekanisme yang sangat konsisten dengan data dan kandidat utama**, bukan akar penyebab yang sudah dibuktikan. RFC 4960 §6.2 menetapkan pengiriman SACK dalam 200 ms sebagai rekomendasi batas waktu maksimum pada kondisi DATA yang belum diakui; dokumentasi kernel Linux 6.8 mencatat default `sack_timeout` 200 ms. Ini mendukung interpretasi, tetapi tidak menunjukkan dengan sendirinya mengapa endpoint menunggu timer pada run tersebut.

Data ini tidak mendukung penyebutan “TCP delayed ACK 200 ms”: jalur NGAP yang diperiksa memakai SCTP port 38412, dan paket yang selaras adalah SCTP SACK. Hipotesis Envoy warm-up juga tidak menjelaskan kemunculan serupa pada baseline. CPU quota tidak mendapat dukungan langsung karena delta throttling nol dan host tidak tampak jenuh pada sampel yang tersedia.

## 8. Apakah variasi berkurang dan bagaimana menginterpretasikannya?

Pengendalian host yang dijalankan kali ini adalah perekaman dan verifikasi kondisi, bukan intervensi: tidak ada service dihentikan, affinity/isolation tidak dipasang, governor tidak diubah. Karena itu kampanye ini **tidak dapat menyimpulkan bahwa pengurangan gangguan host menurunkan variasi**. Variasi lintas-run baseline meningkat pada 8 UE dibanding 2 UE (CV total attach 6.20% menjadi 18.16%); pada mTLS CV total adalah 5.72% dan 7.48%. Metrik p95 dalam-run tetap memperlihatkan tail panjang pada 8 UE. Tidak ada bukti attach gagal atau throttling.

Hasil paling kuat adalah lokalisasi empiris: mayoritas spike selaras dengan penundaan SCTP DATA→SACK sekitar 200 ms dan log Registration Complete yang terlambat, baik di baseline maupun mTLS. Hal ini menunjuk ke jalur transport NGAP/SCTP atau perilaku pemrosesan yang berinteraksi dengan ACK timer. Keterbatasan trace berarti belum bisa dibedakan secara pasti antara timer endpoint SCTP, scheduling endpoint, antrean pemrosesan, dan kaitan persisnya ke PDU latency.

## 9. Keterbatasan dan risiko interpretasi

1. Packet capture tidak didekode menjadi NGAP ASN.1 karena `tshark` tidak tersedia. Capture dibatasi snap length 256 byte dan filter mencakup SCTP/38412 tetapi tidak mencakup TCP/15008; sehingga paket membantu melihat waktu SCTP, bukan merekonstruksi penuh HTTP/2 melalui tunnel mTLS.
2. `perf` menggunakan sampling sekitar 49 Hz. Ini cukup untuk konteks scheduler/IRQ secara kasar, tetapi dapat melewatkan jeda sub-milidetik dan tidak menetapkan urutan kausal presisi.
3. CPU/host disampling berkala, sehingga spike singkat bisa terjadi di antara sampel. CPU busy rendah dan nol throttling adalah bukti terhadap saturasi yang berkelanjutan, bukan bukti bahwa tidak ada kontensi singkat.
4. Tidak ada intervensi terkontrol pada `sack_timeout` (memang tidak diubah agar tidak menambah faktor eksperimen). Hubungan 200 ms adalah korelasi waktu yang kuat, bukan uji sebab-akibat final.
5. Hanya 10 run per sel dan hanya beban 2/8 UE yang dipakai dalam kampanye diagnostik ini. Ini bukan pengganti load sweep utama 1–16/32 UE.
6. Kondisi mTLS adalah Istio `PERMISSIVE`; cakupan mTLS tidak diukur ulang sebagai bagian dari kampanye ini.
7. Saat pemulihan awal, K3s sempat direstart dan sertifikat diperbarui. Kondisi eksperimen dimulai setelah preflight pulih; hasil ini tidak boleh dicampur dengan percobaan sebelum pemulihan tanpa memberi label.

## 10. Kesimpulan dan rekomendasi

Kampanye berhasil menyelesaikan 40 run tanpa kegagalan attach. Spike PDU sekitar 200 ms terjadi pada 8 UE dalam kedua kondisi; tidak muncul pada 2 UE. Pada 10 dari 11 spike, pcap menunjukkan penundaan SCTP SACK sekitar 200–207 ms dan AMF mencatat Registration Complete setelah jeda yang sebanding. Nilai default kernel 200 ms dan rekomendasi RFC membuat delayed-SACK SCTP penjelasan utama yang didukung bukti, tetapi belum terbukti sebagai sebab tunggal. Tidak ada kenaikan cgroup throttling dan sampel host tidak menunjukkan CPU jenuh; Envoy bukan penjelasan tunggal karena baseline juga terkena.

**Status akhir: eksperimen selesai; cluster dan konfigurasi akhir dipulihkan.** Tidak ada kebutuhan mengulang banyak run untuk temuan ini. Jika pembimbing meminta uji kausal lanjutan, langkah yang paling informatif adalah eksperimen terpisah dengan packet capture dan decoding NGAP yang memadai serta manipulasi/validasi SCTP ACK timer pada salinan lingkungan yang aman, bukan mengubah data utama. Jangan mengklaim akar sebab pasti sebelum kontrol tersebut ada.

## Artefak dan reproduksibilitas

Data mentah baru disimpan di [`results/causal_trace_campaign_20261019T1337Z`](../results/causal_trace_campaign_20261019T1337Z/). Folder tersebut berisi event per-UE, ringkasan per-run, statistik deskriptif, pcap, log UE/NF/Envoy, host timeseries, cgroup throttling, trace `perf`, status Kubernetes, dan catatan percobaan/pemulihan. Data lama tidak ditimpa.

- [Ringkasan statistik per kondisi/beban](causal_trace_run_summary_20261019.csv)
- [Timeline 11 spike dan korelasi SCTP/host](causal_trace_spike_timeline_20261019.csv)
- [Laporan preflight/pemulihan awal](causal_trace_campaign_20261019.md)
- [Runner kampanye](../scripts/run_causal_trace_campaign.py)
- [RFC 4960 §6.2, SCTP SACK](https://www.rfc-editor.org/rfc/rfc4960.html#section-6.2)
- [Dokumentasi kernel Linux 6.8, SCTP `sack_timeout`](https://docs.kernel.org/6.8/networking/ip-sysctl.html)

## Tindak lanjut packet-level 20 Oktober 2026

Sepuluh run tambahan 8 UE dengan capture terpisah di namespace gNB dan AMF menangkap dua spike PDU 227 ms. Pada kedua kejadian, DATA SCTP tiba di AMF 13–15 µs setelah dikirim gNB; SACK AMF baru keluar 200.7–203.1 ms kemudian dan log Registration complete muncul sekitar 0.3 ms setelah SACK. Uji SCTP sintetis 8 asosiasi pada timer 200 ms dan 20 ms menghasilkan ACK cepat pada keduanya, jadi timer 200 ms saja belum menjelaskan secara universal pemicunya. Temuan ini mempersempit lokasi ke jalur penerimaan SCTP/pemrosesan AMF, tetapi belum membuktikan timer sebagai penyebab tunggal. Lihat [laporan tindak lanjut](causal_trace_followup_20261020.md) dan [timeline packet-level](../results/causal_trace_causal_followup_20261020/sctp_packet_timeline.csv).

### Addendum lanjutan — penyebab spike sekitar 200 ms

Uji intervensi SCTP lanjutan dan pemeriksaan source Open5GS menemukan bahwa socket NGAP AMF dipasang dengan delayed-SACK 200 ms; tiga spike tambahan tetap menunjukkan SACK tertunda 205–207 ms meskipun sysctl namespace dibaca 20 ms. Nilai sysctl tidak mengubah parameter eksplisit yang dipasang Open5GS pada socket. Batas kausalitas serta bukti paket dijelaskan di [laporan intervensi timer SCTP](causal_trace_timer_intervention_20261020.md).
