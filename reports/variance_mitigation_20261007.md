# Percobaan ulang mitigasi variasi latency — 7 Oktober 2026

## Status

Kampanye pengukuran **tidak dimulai** karena preflight gagal. Tidak ada run latency baru, sehingga tidak ada CSV hasil attach/resource yang dapat dibandingkan. Saya tidak mengisi atau menafsirkan angka pengukuran yang tidak terjadi. Artefak sesi ini tersimpan terpisah di `results/variance_mitigation_20261007/artifacts/`; data dan laporan terdahulu tidak ditimpa.

## 1. Tujuan

Mengulang pemeriksaan awal mitigasi variasi latency secara aman pada on-premises: mencatat kondisi host/cluster, membuat checkpoint, menguji kesiapan 5G Core, lalu menjalankan 2 UE untuk baseline tanpa mTLS dan SBI mTLS PERMISSIVE dengan 5 run per kondisi. Batasan tetap berlaku: kernel tidak diganti, k3s/runtime/jaringan/SCTP/5G Core tidak dihentikan, dan data lama tidak diubah.

## 2. Kondisi host sebelum perubahan

Snapshot host dicatat pada 7 Oktober sekitar 09:56 WIB. Host adalah Ubuntu 22.04.5 LTS, kernel 6.8.0-138-generic, bare-metal dual-boot (bukan VM), AMD Ryzen 5 5625U dengan 6 core/12 logical CPU, RAM 15 GiB, governor `powersave`. Pada sampel, load average 1.00/1.20/1.29, RAM tersedia sekitar 10 GiB, swap tidak terpakai, dan proses CPU tertinggi hanya sekitar 0.4% saat itu. k3s berjalan; runtime containerd disediakan oleh k3s (unit `containerd.service` terpisah tidak ada). Rincian OS, CPU, memori, service, proses, dan konfigurasi awal ada di `results/variance_mitigation_20261007/artifacts/prechange_host_cluster.txt`.

Host telah hidup sekitar 3 hari pada saat snapshot, jam tersinkron, dan node Kubernetes tercatat Ready. Kondisi cluster kemudian menunjukkan workload yang belum sehat, sebagaimana dijelaskan pada bagian preflight.

## 3. Checkpoint dan perubahan service

Karena mesin ini bukan VM dan tidak memiliki mekanisme snapshot host yang tersedia, checkpoint penuh VM tidak dapat dibuat. Sebelum tes, saya membuat checkpoint logis K3s secara root-only: salinan konsisten SQLite datastore memakai SQLite online backup API (integrity check `ok`) dan arsip konfigurasi/server K3s. Arsip berada di `/var/backups/k3s-variance-20261007-095644/` dengan direktori 0700 dan file 0600. Rincian hash dan cakupannya ada di `results/variance_mitigation_20261007/artifacts/checkpoint_info.txt`. Ini bukan backup volume data PVC atau snapshot seluruh OS.

Tidak ada service host yang dihentikan; k3s, jaringan, container runtime, SCTP, dan workload 5G Core dipertahankan. Kernel, governor, affinity, konfigurasi CPU, maupun konfigurasi jaringan tidak diubah. CPU isolation/affinity **tidak diterapkan**: host memiliki 12 logical CPU dan mengubah cpuset berisiko mengganggu node tunggal k3s serta bukan keharusan untuk diagnosis awal.

## 4. Hasil preflight

Node `dean-modern-14-c5m` (192.168.1.30) berstatus Ready. Namun syarat seluruh komponen siap tidak tercapai:

- UE simulator `ueransim-gnb-ues` berada di `CrashLoopBackOff` (0/1). Log menampilkan `GNB_IP:` kosong, lalu UERANSIM berhenti dengan `Bad Inet address: null`.
- PCF dan UDR masih 1/2 Ready dan `CrashLoopBackOff`; log terakhir menunjukkan keduanya gagal menghubungi MongoDB saat proses sebelumnya mulai. MongoDB sekarang memiliki pod Ready dan endpoint, tetapi PCF/UDR belum pulih.
- Metrics Server 0/1 dan Metrics API `MissingEndpoints`; `kubectl top` gagal dengan `Metrics API not available`. Log Metrics Server menunjukkan timeout atau `network is unreachable` saat mengakses API service 10.43.0.1:443 serta kubelet 192.168.1.30:10250. Karena itu CPU/RAM per pod tidak dapat dikumpulkan dengan pengukur yang digunakan kampanye.
- CoreDNS mencatat kegagalan watch ke Kubernetes API dan kegagalan DNS. Dari pod gNB, pencarian `ueransim-gnb` tidak mengembalikan alamat, sementara pencarian service AMF berhasil.
- Sebagian komponen monitoring juga tidak siap (kube-state-metrics dan node-exporter CrashLoopBackOff).

Di sisi lain, gNB berhasil membentuk SCTP ke AMF pada port 38412 dan log mencatat NG Setup berhasil. Itu membuktikan satu bagian jalur signaling hidup, tetapi tidak menggantikan syarat Registration dan PDU Session UE.

## 5. Hasil kampanye 2 UE

Tidak ada pengujian baseline maupun mTLS PERMISSIVE. Jumlah run: **0/5 per kondisi**. Registration, PDU Session, attach success rate, median, p95, standar deviasi, CPU/RAM workload, dan cakupan mTLS untuk percobaan ulang ini: **tidak tersedia**. Saya tidak menjalankan runner karena warm-up UE tidak mungkin berhasil dan Metrics API tidak menyediakan pengukuran resource.

Dengan demikian, tidak ada daftar spike PDU baru dan tidak dapat dinilai apakah spike sekitar 200 ms masih muncul. Perbandingan sebelum/sesudah mitigasi juga tidak sah karena tidak ada sampel pascaperubahan.

## 6. Interpretasi dan batasan

Pengukuran variasi belum dapat menjawab apakah noise host, scheduling, IRQ, atau jalur UE–gNB–AMF/UPF memicu spike. Temuan sesi ini adalah masalah kesiapan cluster: gNB–AMF/SCTP berhasil, tetapi UE gagal karena alamat gNB kosong dan DNS cluster bermasalah; monitoring resource juga gagal menjangkau API/kubelet. Ini bukan bukti penyebab spike historis.

Tidak ada service non-esensial yang dihentikan dan tidak ada mitigasi CPU yang diterapkan, sehingga sesi ini tidak menghasilkan kondisi “setelah mitigasi” untuk dibandingkan. Hasil historis 2 UE pada laporan 3 Oktober tetap hanya referensi lama, bukan hasil pembanding kampanye baru.

## 7. Risiko dan langkah berikutnya

Tidak ada perubahan workload/config yang saya terapkan selama sesi ini, sehingga tidak ada perubahan eksperimen yang perlu dipulihkan. Checkpoint K3s dibiarkan tersedia dan tidak direstore. Saya tidak me-restart k3s, kubelet, jaringan, atau container runtime, karena hal itu berisiko mengganggu komponen yang secara eksplisit harus tetap berfungsi dan masalah tampak berada pada jalur jaringan internal/service discovery cluster.

Sebelum menjalankan ulang kampanye, perlu dipulihkan dan diverifikasi DNS/service networking di dalam pod, seluruh NF termasuk PCF/UDR Ready, gNB–AMF/SCTP tetap terhubung, UE berhasil Registration dan PDU Session, serta Metrics API berfungsi. Setelah itu baru lakukan 5 run per kondisi dengan runner diagnostik yang menyimpan log dan event. Jangan menggabungkan keadaan cluster yang belum sehat ini ke dalam hasil latency.

## Artefak sesi

- Snapshot host dan konfigurasi awal: `../results/variance_mitigation_20261007/artifacts/prechange_host_cluster.txt`
- Status node/pod/endpoints/Metrics API: `../results/variance_mitigation_20261007/artifacts/preflight_state.txt`
- Bukti log UE, gNB/SCTP, CoreDNS, Metrics Server, PCF, dan UDR: `../results/variance_mitigation_20261007/artifacts/preflight_diagnostics.txt`
- Informasi checkpoint dan SHA-256: `../results/variance_mitigation_20261007/artifacts/checkpoint_info.txt`
