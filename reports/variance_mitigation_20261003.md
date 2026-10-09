# Laporan mitigasi variasi latency — 3 Oktober 2026

## 1. Tujuan eksperimen

Menilai secara aman apakah proses latar belakang atau penjadwalan CPU host berkaitan dengan variasi latency 5G Core, tanpa mengubah desain pengukuran, kernel, atau data lama. Kampanye yang diminta adalah preflight lalu 2 UE, baseline dan SBI mTLS PERMISSIVE, minimal lima run per kondisi.

## 2. Kondisi host sebelum perubahan

Pemeriksaan dilakukan pada 3 Oktober 2026 sekitar 22:00 WIB. Target adalah laptop `dean-Modern-14-C5M`, Ubuntu 22.04.5 LTS, kernel `6.8.0-138-generic`, AMD Ryzen 5 5625U, 12 logical CPU (6 core/12 thread), RAM 15 GiB, swap 2 GiB. Governor seluruh CPU terbaca `powersave`; load average sekitar 0.34–0.72, RAM tersedia sekitar 10.8 GiB, dan sampel `top` menunjukkan CPU idle 92.7%. Proses dengan CPU tertinggi pada sampel adalah `k3s-server` (~25.9%), Firefox (~5.8%), proses web terisolasi dan Codex (~4.5%), `containerd` (~4.3%), `gnome-shell` (~4.1%) dan Prometheus (~3.9%). Layanan pengindeksan file `tracker-miner-fs-3.service` juga aktif pada sesi pengguna. Konfigurasi cluster yang terbaca: k3s/Kubernetes v1.36.3+k3s1, containerd 2.3.2-k3s2, node IP 192.168.1.30 dan Flannel VXLAN; PeerAuthentication namespace `open5gs` adalah PERMISSIVE. Ini hanya snapshot sesaat, bukan bukti kausal variasi latency.

Host bukan VM (`systemd-detect-virt: none`). Partisi root `/dev/nvme0n1p6` memakai ext4; tool snapshot hypervisor/Timeshift/Snapper/LVM snapshot tidak tersedia. Karena checkpoint VM yang diminta tidak dapat dibuat, tidak ada perubahan yang diterapkan.

## 3. Service yang dihentikan atau dipertahankan

Tidak ada service yang dihentikan. Service latar belakang yang terdeteksi aktif dan dicatat sebelum keputusan ini meliputi `unattended-upgrades`, `packagekit`, `cron`, `gdm` (GUI), `cups`, `cups-browsed`, `snapd`, dan `power-profiles-daemon`; aplikasi GUI Firefox juga aktif. Semua dipertahankan, termasuk `tracker-miner-fs-3.service` pada user session. `k3s`, `containerd`, NetworkManager, DNS/network services, monitoring Kubernetes, dan seluruh komponen 5G Core tidak disentuh. Modul kernel SCTP terlihat termuat, tetapi tabel endpoint SCTP tidak menunjukkan endpoint aktif pada saat pengambilan.

## 4. CPU affinity/isolation

Tidak diterapkan. Host menyediakan 12 logical CPU dan cpuset efektif `0–11`; tidak dibuat affinity/cpuset baru untuk k3s, NF, gNB, UE, atau service lain. Tidak ada perubahan governor atau isolasi CPU. Karena host bukan VM, konfigurasi eksperimen tidak dapat disebut sebagai VM/vCPU isolation.

## 5. Hasil preflight

Preflight **gagal**, sehingga pengukuran tidak dijalankan. Saat pemeriksaan, node Kubernetes `dean-modern-14-c5m` berstatus `NotReady` dengan kondisi `Ready=Unknown`, alasan `NodeStatusUnknown` / “Kubelet stopped posting node status”, dan taint `node.kubernetes.io/unreachable`. Banyak pod sedang `Terminating` atau penggantinya `Pending`; beberapa komponen Open5GS sebelumnya 1/2 Ready, MongoDB tidak memiliki endpoint, PCF dan UDR `CrashLoopBackOff`, sedangkan gNB dan UE simulator `CrashLoopBackOff`. Dengan demikian syarat semua pod Ready tidak terpenuhi, koneksi gNB–AMF tidak dapat dinyatakan aktif, dan Registration/PDU session tidak dicoba.

Kondisi node dan pod ini sudah ada pada pemeriksaan read-only awal, sebelum mitigasi apa pun. Uptime host saat dicatat sekitar tujuh menit, sehingga host baru saja boot/restart sebelum sesi pengukuran ini. Diagnosis log memperjelas ketidakcocokan waktu: saat boot, log timesyncd mencatat waktu lokal 4 Oktober 04:53, lalu sinkronisasi NTP pada 3 Oktober 21:54 WIB—koreksi mundur sekitar 6 jam 59 menit. Pada 22:13 WIB, k3s masih menolak sertifikat dengan `notBefore=2026-10-03T20:53:55Z` dan token service account sebagai “not valid yet”; timestamp lease juga berada di masa depan dan event memiliki umur `<invalid>`. Ini merupakan indikasi kuat bahwa lompatan jam saat boot membuat kredensial yang diterbitkan saat waktu salah belum berlaku setelah NTP mengoreksi jam, sehingga node/kontrol Kubernetes tidak sehat. Penyebab setting jam awal (termasuk pengaruh dual-boot/RTC) belum dipastikan; saat ini NTP menyatakan jam tersinkron dan RTC local TZ `no`.

## 6. Hasil uji 2 UE baseline dan mTLS

Tidak ada run baru pada baseline atau SBI mTLS PERMISSIVE. Attach success, Registration latency, PDU latency, dan total attach latency baru: **tidak tersedia**. Menguji ketika node dan simulator tidak sehat akan menghasilkan data yang tidak layak dibandingkan dengan eksperimen sebelumnya.

## 7. Perbandingan dengan eksperimen sebelumnya

Untuk referensi historis, file `results/load_sweep_run_level_analysis.csv` memuat 20 run untuk 2 UE pada masing-masing kondisi. Ringkasan di bawah menggunakan run sebagai unit: median dihitung dari nilai median per-run; p95 adalah nearest-rank p95 di antara nilai median per-run; SD adalah sample standard deviation di antara median per-run. Kolom P95 dalam-run juga tersedia pada artefak CSV. Ini **bukan** perbandingan sebelum/sesudah mitigasi, karena tidak ada kampanye baru.

| Kondisi lama, 2 UE (20 run) | Attach berhasil | Total latency: median run-median (ms) | p95 run-median (ms) | SD run-median (ms) | Median P95 per-run (ms) | CPU NF median mean/run (mCPU) | RAM NF median mean/run (MiB) | CPU proxy median mean/run (mCPU) | RAM proxy median mean/run (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Baseline tanpa mTLS | 20/20 | 62.0 | 241.0 | 55.08 | 66.95 | 23.5 | 98 | 0* | 0* |
| SBI mTLS PERMISSIVE | 20/20 | 169.0 | 192.5 | 29.40 | 181.15 | 27.0 | 99 | 67 | 296 |

\*Tidak ada sidecar pada baseline; nol di data lama berarti tidak teramati/tidak berlaku, bukan konsumsi aktual proxy sebesar nol. Nilai lama mencakup spike PDU yang menaikkan p95 dan SD; karena itu median dan p95 bersama-sama lebih informatif. Rincian seluruh statistik dan jumlah sampel tersedia pada [CSV referensi historis](../results/variance_mitigation_20261003/artifacts/historical_reference_2ue_stats.csv).

## 8. Daftar spike latency yang masih muncul

Tidak ada spike baru yang dapat diperiksa setelah mitigasi karena eksperimen tidak dijalankan. Namun, data historis 2 UE sudah berisi PDU latency ≥200 ms: baseline run 3 (214 dan 218 ms), baseline run 6 (220 dan 214 ms), serta SBI mTLS PERMISSIVE run 5 (229 dan 234 ms). Kedua UE mengalami spike pada masing-masing run tersebut, sehingga peristiwa dalam satu run tampak bersamaan; hal ini belum menentukan penyebabnya. Daftar per UE tersedia di [CSV spike historis](../results/variance_mitigation_20261003/artifacts/historical_2ue_pdu_spikes_ge200ms.csv).

## 9. Interpretasi variasi

Belum dapat disimpulkan apakah pengurangan noise menurunkan standar deviasi atau p95, karena service tidak dihentikan dan tidak ada pengukuran sesudah perubahan. Snapshot host memperlihatkan proses GUI/background dan `powersave`, tetapi sampel CPU saat itu cukup idle; satu snapshot tidak membuktikan bahwa proses-proses tersebut menyebabkan spike. Bukti yang kuat saat ini adalah masalah waktu/kredensial pada k3s dan kesiapan node, bukan beban CPU tinggi: k3s mencatat sertifikat/token belum valid setelah koreksi waktu, lalu status node menjadi NotReady dan pod tidak dapat pulih. Ini menjelaskan gangguan cluster sekarang, tetapi tidak membuktikan penyebab spike latency eksperimen terdahulu.

Spike PDU lama pada dua UE di run yang sama konsisten dengan adanya faktor bersama dalam run, tetapi lokasinya (host, penjadwalan, jaringan, atau jalur UE–gNB–AMF/UPF) tidak dapat dipisahkan dari CSV agregat tersebut. Perbandingan baru dengan spike log/trace belum tersedia.

## 10. Risiko, keterbatasan, dan langkah berikutnya

Tidak ada perubahan sistem maupun penimpaan data sebelumnya, jadi tidak ada perubahan eksperimen yang perlu di-rollback. Karena host ini bare-metal dual-boot dengan ext4 dan tidak ada mekanisme snapshot sistem terpasang, checkpoint yang diminta tidak dapat dibuat setara snapshot VM. Artefak keadaan awal dan diagnosis tersimpan di `results/variance_mitigation_20261003/`. Jangan mulai kampanye latency sampai masalah waktu/kredensial k3s dipulihkan, node Ready, seluruh pod terkait Ready, MongoDB memiliki endpoint, gNB–AMF dan SCTP tervalidasi, serta UE berhasil Registration dan PDU Session pada preflight. Dokumentasi resmi K3s menyebut rotasi sertifikat manual dilakukan dengan menghentikan K3s, menjalankan `k3s certificate rotate`, lalu menyalakannya kembali ([K3s certificate CLI](https://docs.k3s.io/cli/certificate)). Selain batas instruksi tersebut, sesi ini tidak memiliki hak root: `sudo -n` meminta password dan akses ke `/var/lib/rancher/k3s/server` ditolak. Karena saya tidak dapat membuat backup kredensial/datastore atau memvalidasi sertifikat server sebagai root, pemulihan belum dijalankan. Setelah cluster pulih dan checkpoint tersedia, jalankan 5 run per kondisi seperti rancangan. Catat ulang beban host dan status node tepat sebelum dan sesudah run; bandingkan metrik run-level terhadap referensi historis di atas.

### Artefak

- [Snapshot kondisi host, service, k3s, pod, konfigurasi keamanan, dan event](../results/variance_mitigation_20261003/artifacts/host_baseline.txt)
- [Bukti sinkronisasi waktu dan error autentikasi k3s](../results/variance_mitigation_20261003/artifacts/time_k3s_auth_diagnostics.txt)
- [Statistik referensi historis 2 UE](../results/variance_mitigation_20261003/artifacts/historical_reference_2ue_stats.csv)
- [Daftar spike PDU historis ≥200 ms](../results/variance_mitigation_20261003/artifacts/historical_2ue_pdu_spikes_ge200ms.csv)
