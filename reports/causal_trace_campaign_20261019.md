# Laporan Preflight Investigasi Variasi Latensi — 2026-10-19

ID pengambilan bukti: `20261019T131355Z`  
Direktori artefak: `results/causal_trace_campaign_20261019T131355Z/`

## 1. Tujuan investigasi

Kampanye ini direncanakan untuk menelusuri sumber variasi latency attach 5G Core dengan merekam log UE/gNB/Open5GS/Envoy, paket NGAP dan SBI, statistik host, serta throttling CPU per run. Rencana run pertama adalah baseline dan SBI mTLS PERMISSIVE pada 2 UE, masing-masing 10 run. Tahap 8 UE hanya akan dilakukan bila spike tidak tertangkap pada tahap pertama.

## 2. Keputusan pelaksanaan

**Pengukuran attach tidak dijalankan: 0 run baseline dan 0 run mTLS.** Preflight gagal sehingga simulasi tidak memenuhi kondisi valid: node K3s berstatus `NotReady` dengan kondisi `Unknown`, Kubelet berhenti mengirim status, beberapa pod inti tidak siap atau crash-loop, gNB crash-loop, UE berstatus Error, dan Metrics API tidak tersedia. Menjalankan UE pada keadaan ini tidak akan menghasilkan perbandingan yang sah. Tidak ada penghapusan pod atau perubahan konfigurasi workload untuk memaksa pengujian.

## 3. Mesin dan checkpoint

Mesin terdeteksi sebagai bare-metal (`systemd-detect-virt` menghasilkan `none`), bukan VM. Spesifikasinya: Ubuntu 22.04.5 LTS, kernel `6.8.0-138-generic`, AMD Ryzen 5 5625U dengan 6 core/12 thread, RAM sekitar 15 GiB, governor `powersave`. Karena tidak ada VM, snapshot VM tidak dapat dibuat.

Saya menyimpan arsip preflight baca-saja yang berisi kondisi host, node/pod/event Kubernetes, deskripsi pod, versi alat, waktu/NTP, dan hasil pemeriksaan SCTP/interface. Arsip ini **bukan checkpoint pemulihan** dan tidak menggantikan snapshot atau backup cluster. Tidak ada data lama yang ditimpa. Saya tidak menghentikan service, mengubah governor, mengganti kernel, mengubah affinity, atau mengubah service/pod.

## 4. Kondisi host dan perangkat lunak

K3s melaporkan `v1.36.3+k3s1`; container runtime pada node dilaporkan `containerd://2.3.2-k3s2`. Image workload menunjukkan Open5GS `2.7.0`, UERANSIM `3.2.6`, dan Istio proxy `1.24.2`. Governor CPU adalah `powersave`. Jam host menunjukkan NTP aktif dan tersinkron; offset yang dilaporkan `-1.200 ms`.

Daftar service aktif, daftar proses CPU tertinggi, alamat/rute jaringan, versi, dan inventaris tool tersimpan dalam artefak. `tcpdump` dan `perf` terpasang; `trace-cmd`, `tshark`, dan `bpftrace` tidak ditemukan pada PATH. Karena run tidak dimulai, tidak ada packet capture maupun trace kernel yang dibuat.

## 5. Hasil preflight Kubernetes dan 5G

Node `dean-modern-14-c5m` (`192.168.1.30`) menunjukkan `Ready=Unknown`, dengan pesan `Kubelet stopped posting node status`. Pod inti 5G memiliki keadaan campuran: container aplikasi sejumlah NF hidup, tetapi sidecar belum Ready; PCF, SMF, dan UDR berada pada `CrashLoopBackOff`; gNB `CrashLoopBackOff`; UE berstatus `Error`; pod WebUI tidak siap. Metrics Server dan Metrics API tidak berfungsi. Karena itu:

- Seluruh pod tidak Ready.
- gNB–AMF tidak dapat dinyatakan terhubung dari pemeriksaan ini.
- Registration dan PDU Session tidak dapat diuji sebagai preflight baru.
- Restart/error Kubernetes sudah ada sebelum kampanye.
- Keadaan SCTP aktif untuk asosiasi gNB–AMF tidak dapat dibuktikan; tidak ada asosiasi yang tervalidasi.

Rincian status, jumlah restart, image, event, dan deskripsi pod ada pada `artifacts/pods_all.json`, `artifacts/node_conditions.txt`, `artifacts/open5gs_describe.txt`, `artifacts/events_all.txt`, dan `artifacts/pod_images_and_conditions.txt`.

## 6. Temuan akses log dan waktu

Permintaan `kubectl logs` untuk AMF, SMF, UPF, dan gNB gagal saat API server menghubungi kubelet pada port 10250. Error TLS menyatakan sertifikat kubelet belum berlaku sampai `2026-10-19T19:10:48Z`, padahal waktu host saat pemeriksaan `2026-10-19T13:14Z` dan NTP aktif. Pemeriksaan baca-saja `journalctl -u k3s` kemudian mengonfirmasi API server berulang kali menolak sertifikat client dengan `notBefore=2026-10-19T19:10:48Z`, dan juga menolak service-account token sebagai “not valid yet”. Karena itu, mekanisme langsung yang menghalangi Kubelet melapor adalah kredensial node/pod yang belum valid menurut jam host; kondisi `NodeStatusUnknown` dan kegagalan metrics/log sejalan dengan penolakan autentikasi ini. Penyebab mengapa waktu mulai berlaku kredensial berada hampir enam jam di masa depan belum diketahui. Jam host saat ini tersinkron NTP, sehingga bukti ini tidak mendukung klaim bahwa host saat pengambilan bukti sedang memiliki clock drift besar. Potongan jurnal tersimpan pada `artifacts/k3s_journal_tail.txt` dan waktu/NTP pada `artifacts/clock_sync.txt`.

## 7. Layanan dan intervensi host

Tidak ada service yang dihentikan. Service inti (`k3s`, container runtime, jaringan), monitoring, GUI, dan service lain dibiarkan sesuai keadaan awal. Tidak ada CPU isolation/affinity, IRQ affinity, governor performance, manipulasi CPU quota, perubahan SCTP, atau kernel RT. Seluruh pengukuran latency, keberhasilan attach, resource per run, dan coverage mTLS: **tidak tersedia**, karena kampanye berhenti sebelum run pertama.

## 8. Statistik, spike, dan penentuan penyebab

Median, p95, standar deviasi, CV, dan statistik lain tidak dihitung karena tidak ada sampel run. Tidak ada spike baru yang ditangkap dan tidak ada pcap/trace untuk melokalisasi jeda. Data kampanye terdahulu tidak dipakai sebagai pengganti pengukuran baru.

## 9. Interpretasi dan batas kesimpulan

Hasil sesi ini bukan bukti tentang penyebab latency attach. Yang berhasil dipastikan adalah bahwa preflight host/cluster saat sesi ini tidak sehat, Kubernetes tidak menerima status node terkini, serta pengambilan log dari kubelet gagal karena validitas waktu sertifikat. Sinkronisasi NTP host sendiri tampak aktif dan selisihnya kecil. Bukti yang tersedia belum cukup untuk menyatakan bahwa scheduler, IRQ, CPU quota, mTLS, atau jalur UE–gNB–AMF menyebabkan variasi latency.

## 10. Artefak dan langkah berikutnya

Bukti preflight dan checksumnya disimpan di `results/causal_trace_campaign_20261019T131355Z/artifacts/`; daftar file terdapat pada `SHA256SUMS`. Laporan ini tidak mengubah hasil eksperimen lama. Jurnal K3s yang dibaca tanpa perubahan mengonfirmasi penolakan sertifikat client dan service-account token yang belum berlaku; kutipan mentah tersimpan di `artifacts/k3s_journal_tail.txt`.

Keputusan: **berhenti pada preflight; kampanye belum dapat dilanjutkan secara valid.** Agar dapat mengulang, pulihkan dulu kesehatan K3s dan NF, cari penyebab `NodeStatusUnknown` dan ketidakcocokan sertifikat kubelet, pastikan seluruh pod Ready, Metrics API tersedia, asosiasi SCTP gNB–AMF aktif, dan satu UE berhasil Registration serta PDU Session. Setelah itu snapshot/backup yang dapat dipulihkan perlu dibuat (mesin ini bare-metal, sehingga bukan snapshot VM), baru kampanye baru dapat dijalankan di direktori baru. Pemeriksaan pemulihan tersebut sebaiknya dimulai dari log lokal `k3s`/kubelet dan status sertifikat/waktu dengan akses administratif; jangan ubah waktu sistem atau rotasi sertifikat sebelum penyebab dan dampaknya pada cluster dipahami.
