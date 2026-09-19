# Hasil Ablasi UPF-in-Mesh (Bagian B, `tahap3d-instruksi-validasi-pareto.md`)

**Status: throughput TIDAK DAPAT DIUKUR — koneksi data-plane gagal total saat UPF
dipaksa masuk mesh (Envoy diaktifkan, port N3/N4 dikecualikan).**

Bukan angka Mbps yang lebih rendah, melainkan kegagalan koneksi TCP total. Ini
sendiri adalah temuan yang valid untuk baris (c) Tabel 3.2.

## Prosedur yang dijalankan

1. UPF dipatch masuk mesh (`sidecar.istio.io/inject` diaktifkan).
2. Port N3 (GTP-U 2152) dan N4 (PFCP 8805) dikecualikan dari intersepsi Envoy
   (persis sesuai runbook).
3. gNB + UE direstart, re-attach berhasil (Registration + PDU Session sukses,
   TUN interface `uesimtun0` up, IP `10.45.0.20`).
4. Percobaan `measure_throughput.py 10 upf-in-mesh` (otomatis, 10 iterasi):
   **seluruh 10 iterasi gagal** ("GAGAL, skip"), CSV keluar kosong (cuma header).
5. Diagnosis manual (1x, verbose, dari dalam pod UE via `kubectl exec`):
   - `ping` ICMP ke iperf3-server (10.42.0.145) dari tun IP (10.45.0.20):
     **berhasil**, 0% packet loss, RTT ~0.8ms.
   - `iperf3 -c 10.42.0.145 -B 10.45.0.20 -t 5`:
     **gagal** — `iperf3: error - unable to send control message: Broken pipe`.
   - Log Envoy istio-proxy UPF pada jendela waktu yang sama:
     ```
     "10.42.0.145:5201" InboundPassthroughCluster - ... 10.45.0.20:34353 UF,URX
     ```
     `UF` = upstream connection failure, `URX` = retry limit exceeded.

## Interpretasi

Trafik data-plane (iperf3, TCP port 5201) yang melewati UPF setelah dekapsulasi
GTP-U pada dasarnya adalah trafik **transit/forwarding Layer-3** (UPF bertindak
sebagai router, bukan endpoint aplikasi yang menerima trafik untuk dirinya
sendiri). iptables Envoy pada sidecar UPF tetap mencegat trafik ini dan
mengklasifikasikannya sebagai trafik *inbound* ke pod UPF (`InboundPassthroughCluster`),
padahal trafik tersebut sebenarnya cuma numpang lewat menuju tujuan eksternal
(iperf3-server). Envoy gagal meneruskan koneksi ini dengan benar (UF/URX),
sehingga TCP connection putus total — walau ICMP (yang tidak melalui listener
port Envoy) tetap tembus normal.

Temuan ini **mengonfirmasi secara empiris** kenapa metodologi penelitian ini
(Sub-bab 3.2/3.4.3) mengharuskan UPF **dikecualikan sepenuhnya dari mesh**
(bukan cuma pengecualian port N3/N4 saja) — sejalan dengan kendala #2 pada
Tabel 3.5 (temuan Tahap 3 AKS: "UPF requiring full mesh exclusion, not just
inbound port exclusion, due to outbound NAT'd traffic still being intercepted
by Envoy"). Ablasi ini pada dasarnya mereplikasi kendala yang sama pada
on-premises, dengan bukti log Envoy yang eksplisit.

## Untuk Tabel 3.2 baris (c)

Nilai yang disarankan: **"Gagal total / tidak dapat diukur (koneksi TCP
diputus Envoy — lihat Sub-bab 3.7 & `results/throughput_upf-in-mesh_FINDING.md`)"**,
bukan angka Mbps. Baseline pembanding kondisi normal (UPF di luar mesh, mTLS
aktif): `results/throughput_mtls.csv`, rata-rata ~305,7 Mbps received.
