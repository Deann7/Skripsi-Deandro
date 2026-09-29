# Catatan Preflight Kampanye Ulang Load Sweep

**Status: dihentikan sebelum run pengukuran pertama.** Tidak ada latency run yang dicatat dan tidak ada kesimpulan performa dari kampanye ini.

Rencana kampanye adalah on-premises, baseline dan SBI mTLS PERMISSIVE, 1/2/4/8/16/32 UE, 20 run untuk tiap kombinasi. Cluster yang aktif telah diverifikasi sebagai node k3s on-premises `192.168.1.30`. Penyediaan subscriber sampai 32 UE berhasil. Persiapan baseline kemudian dijalankan, tetapi warm-up 1 UE gagal pada tiga upaya, sehingga syarat stabilitas sebelum run pertama tidak terpenuhi.

Temuan diagnostik selama preflight:

- Log UERANSIM menunjukkan timer NAS T3511 kedaluwarsa dan UE mencoba registrasi ulang.
- Log gNB menunjukkan asosiasi SCTP ke AMF terputus (`Association terminated for AMF[2]`); setelah itu gNB melaporkan `AMF selection for UE failed. Could not find a suitable AMF` ketika Initial NAS message tiba.
- Satu restart Deployment gNB dilakukan untuk memulihkan asosiasi. Pod baru melaporkan NG Setup berhasil, tetapi warm-up baseline tetap tidak mencapai attach stabil dalam tiga upaya.
- Karena baseline belum stabil, kampanye tidak memulai pengambilan 20 run dan tidak ada CSV hasil run yang dipertahankan.

Skrip akhirnya mengembalikan kondisi SBI mTLS PERMISSIVE dan Deployment UE ke 2 UE. Verifikasi setelah pemulihan menunjukkan pod Open5GS SBI dan sidecar Ready, asosiasi NG Setup berhasil, dan log UERANSIM menunjukkan kedua UE menyelesaikan Registration serta PDU Session Establishment.

Kegagalan preflight ini adalah masalah kestabilan jalur gNB–AMF pada transisi kondisi, bukan bukti bahwa beban UE menyebabkan latency memburuk. Karena tidak ada run yang terkumpul, median, standar deviasi, p95, overhead, serta perbandingan retry/resource untuk kampanye ini **belum dapat dihitung**. Investigasi akar masalah transisi baseline perlu dilakukan sebelum kampanye baru; hasil kampanye sebelumnya tetap merupakan satu-satunya dataset load sweep lengkap.
