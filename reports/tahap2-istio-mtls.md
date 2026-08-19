# Rencana & Runbook Tahap 2 — Istio Strict mTLS (on-prem, cluster sama)

Status: **rencana/belum dieksekusi**. Dokumen ini adalah runbook untuk dijalankan langsung di VM k3s (cluster yang sama dengan Tahap 1), supaya perbandingan Tahap 1 vs Tahap 2 apple-to-apple (topologi identik, hanya menambahkan layer mTLS).

## 1. Tujuan

Mengukur overhead performa (Registration & PDU Session latency, resource usage) akibat penambahan Zero Trust / mutual TLS berbasis Istio pada SBI (Service-Based Interface) antar Network Function 5G Core, dengan pipeline pengukuran **identik** dengan Tahap 1 (`scripts/measure_attach_latency.py`, tanpa modifikasi).

## 2. Cakupan Mesh — Mana yang Di-mesh, Mana yang Tidak

5G Core SBA memakai dua jenis interface yang berbeda protokol, jadi **tidak semua traffic relevan untuk mTLS berbasis Istio**:

| Interface | Protokol | Contoh | Masuk mesh (Istio sidecar)? |
|---|---|---|---|
| SBI (Namf, Nsmf, Npcf, Nnrf, Nudm, Nudr, Nausf, Nnssf, Nbsf) | HTTP/2 | AMF↔AUSF, SMF↔PCF, dst | **Ya** — ini fokus Zero Trust di skripsi ini |
| N2 (AMF↔gNB, NGAP) | SCTP | `open5gs-amf-ngap` | **Tidak** — Envoy/Istio tidak proxy SCTP |
| N3/N4 (UPF↔gNB, UPF↔SMF) | GTP-U / PFCP (UDP) | data plane | **Tidak** — data plane, di luar cakupan SBA |
| RF-sim / radio (UERANSIM gNB↔UE) | proprietary UDP | simulasi radio | **Tidak** |
| MongoDB wire protocol | TCP custom | NF↔MongoDB | Opsional, default **tidak** (bukan SBI) |

Jadi pod yang **di-inject sidecar**: `amf, ausf, bsf, nrf, nssf, pcf, scp, smf, udm, udr` (namespace `open5gs`).
Pod yang **dikecualikan** dari injection: `mongodb`, `webui`, `upf`, dan seluruh pod `ueransim-gnb-*` (gNB + UE simulator).

Untuk **AMF** perlu perhatian khusus: pod yang sama menghadap dua interface (SBI/HTTP2 ke NF lain, dan N2/SCTP ke gNB). Solusinya exclude port N2 (38412) dari intersepsi Envoy lewat annotation, bukan exclude seluruh pod (karena AMF tetap harus ikut mTLS di sisi SBI-nya).

## 3. Langkah Eksekusi (jalankan di VM k3s)

### 3.1 Install Istio

```bash
curl -L https://istio.io/downloadIstio | ISTIO_VERSION=1.24.2 sh -
cd istio-1.24.2
export PATH=$PWD/bin:$PATH

# profil "minimal" -> hemat resource, VM cuma 6 vCPU/9.5GB dan sudah dipakai penuh oleh Open5GS + monitoring
istioctl install --set profile=minimal -y
```

### 3.2 Aktifkan auto-injection di namespace `open5gs`

```bash
kubectl label namespace open5gs istio-injection=enabled
```

### 3.3 Kecualikan pod non-SBI dari mesh

Tambahkan annotation berikut ke masing-masing Deployment (patch `--set` Helm sesuai chart, atau `kubectl patch`):

```bash
# UPF, WebUI, MongoDB, UERANSIM (gNB+UE) -> keluar dari mesh sepenuhnya
for dep in open5gs-upf open5gs-webui open5gs-mongodb; do
  kubectl patch deployment "$dep" -n open5gs -p \
    '{"spec":{"template":{"metadata":{"annotations":{"sidecar.istio.io/inject":"false"}}}}}'
done

kubectl patch deployment ueransim-gnb-ues -n open5gs -p \
  '{"spec":{"template":{"metadata":{"annotations":{"sidecar.istio.io/inject":"false"}}}}}'
kubectl patch deployment ueransim-gnb -n open5gs -p \
  '{"spec":{"template":{"metadata":{"annotations":{"sidecar.istio.io/inject":"false"}}}}}'
```

```bash
# AMF -> tetap di-mesh (butuh mTLS di sisi SBI), tapi exclude port N2/NGAP (SCTP 38412) dari Envoy
kubectl patch deployment open5gs-amf -n open5gs -p \
  '{"spec":{"template":{"metadata":{"annotations":{
    "traffic.sidecar.istio.io/excludeInboundPorts":"38412",
    "traffic.sidecar.istio.io/excludeOutboundPorts":"38412"
  }}}}}'
```

### 3.4 Restart NF yang perlu masuk mesh

```bash
for nf in amf ausf bsf nrf nssf pcf scp smf udm udr; do
  kubectl rollout restart deployment/open5gs-$nf -n open5gs
done
kubectl rollout status deployment -n open5gs --timeout=180s
```

Verifikasi tiap pod SBI sudah punya 2 kontainer (`istio-proxy` + NF-nya):

```bash
kubectl get pods -n open5gs -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.spec.containers[*].name}{"\n"}{end}'
```

### 3.5 Terapkan PeerAuthentication STRICT

```bash
kubectl apply -f configs/istio-peerauthentication.yaml
```

### 3.6 Verifikasi mTLS aktif

```bash
istioctl x describe pod -n open5gs $(kubectl get pod -n open5gs -l app.kubernetes.io/name=open5gs-amf -o jsonpath='{.items[0].metadata.name}')
# cek baris "STRICT" di output PeerAuthentication
```

Pastikan juga NF non-mesh (UPF, gNB/UE) tetap berjalan normal — SBI antar-NF sekarang mTLS, tapi N2/N3/RF-sim tidak terpengaruh.

### 3.7 Ulangi pipeline pengukuran (identik Tahap 1)

```bash
python3 scripts/measure_attach_latency.py 30
```

Pastikan jumlah iterasi, definisi metrik, dan subscriber (2 IMSI yang sama) tetap identik dengan Tahap 1 agar valid dibandingkan.

## 4. Rencana Analisis Perbandingan (Tahap 1 vs Tahap 2)

Mengacu ke limitasi statistik yang dicatat di [`reports/tahap1-baseline.md`](tahap1-baseline.md#6-catatan--limitasi):

- Gunakan uji nonparametrik (Mann-Whitney U) pada `total_latency_ms`, bukan t-test, karena distribusi Tahap 1 skewed + ada outlier.
- Laporkan median & IQR sebagai pembanding utama (lebih robust terhadap outlier dibanding mean), mean/p95/p99 tetap disajikan sebagai pelengkap.
- Effect size (mis. Cliff's delta) untuk kuantifikasi besar perbedaan, bukan hanya signifikansi.
- Overhead resource (CPU/RAM) per pod SBI dibandingkan sebelum/sesudah sidecar injection — sidecar Envoy sendiri menambah baseline resource usage per pod, ini bagian dari trade-off yang diukur, bukan noise.

## 5. Risiko/Catatan untuk VM Resource-Constrained

VM Tahap 1 sudah menunjukkan CPU jitter di bawah beban (lihat kendala #10, #13 di `tahap1-baseline.md`) dengan resource 6 vCPU/9.5GB tanpa Istio. Menambah istiod + ~10 sidecar Envoy akan menambah tekanan CPU/RAM lebih lanjut. Ini **diharapkan** secara substantif (memang bagian dari trade-off yang diukur), tapi perlu dibedakan dari confound tak terduga — pantau resource VM (`kubectl top nodes/pods`) sebelum mulai pengukuran untuk memastikan sistem sudah stabil pasca-instalasi Istio (bukan masih dalam masa startup/warm-up).

## 6. Selanjutnya

Setelah Tahap 2 selesai dan data terkumpul, tulis laporan `reports/tahap2-mtls.md` dengan struktur sama seperti `tahap1-baseline.md` (Tujuan, Lingkungan, Kendala, Pipeline, Hasil, Catatan & Limitasi), lalu lanjut Tahap 3 (replikasi ke AKS).
