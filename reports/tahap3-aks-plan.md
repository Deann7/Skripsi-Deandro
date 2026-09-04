# Rencana & Runbook Tahap 3 — Replikasi ke Azure Kubernetes Service (AKS)

Status: **selesai dieksekusi** (AKS region `indonesiacentral`, `Standard_D4s_v5`, 1 node — deviasi dari rekomendasi Bagian 0 karena keterbatasan kuota subscription trial). Hasil mentah di `results/*_aks_*`, config live-export di `configs/*-aks.yaml`. Laporan naratif lengkap menyusul di `reports/tahap3-aks-mtls.md` (belum ditulis). Ringkasan cepat:

- **Overhead mTLS PERMISSIVE (AKS)**: attach latency mean +195.1% (vs +193.8% on-prem) — overhead relatif konsisten lintas platform meski baseline absolut AKS ~63.6% lebih cepat (beda spek VM, bukan efek platform murni — lihat catatan deviasi Bagian 0 di atas).
- **STRICT mTLS**: gagal identik dengan on-prem (`connection_termination` pada trafik SBI yang di-route via pod IP langsung/`PassthroughCluster`) — mengonfirmasi root cause adalah keterbatasan arsitektur Open5GS (service discovery berbasis pod IP), bukan spesifik platform.
- **Throughput data-plane**: nyaris tidak berubah (no-ZT 615.03 Mbps vs mTLS 608.74 Mbps, -1.0%) — sesuai ekspektasi karena UPF dikeluarkan total dari mesh (N3/N4/N6 bukan lingkup SBI).
- **Resource overhead**: +38.2 millicore CPU dan +424.5 MiB RAM total untuk 14 NF ter-mesh (~2.7m CPU, ~30.3 MiB RAM per sidecar `istio-proxy`).
- **Temuan tambahan (khusus AKS, tidak muncul di on-prem)**: CIS Benchmark node AKS memblokir modul kernel SCTP secara default (perlu `modprobe` manual tiap node di-recreate); UPF harus dikeluarkan total dari mesh (bukan cuma exclude port) karena trafik NAT outbound-nya ikut ter-intercept Envoy dan merusak throughput; MTU mismatch `ogstun` (1500) vs tunnel UE (1400) dikombinasikan dengan Azure yang memblokir ICMP menyebabkan PMTU black-hole silent.

## 0. Keputusan Terbuka (perlu diputuskan sebelum eksekusi)

1. **Ukuran node pool AKS** — belum diputuskan. Opsi:
   - Samakan spek dengan host dual boot (6 core / 15 GB) supaya perbandingan on-prem vs AKS lebih apple-to-apple dari sisi kapasitas compute (mis. `Standard_D6s_v5` atau setara).
   - Pakai default/minimum AKS (mis. `Standard_D2s_v5`, 2 vCPU/8GB) — lebih murah untuk eksperimen, tapi hasil akan otomatis lebih lambat dan tidak murni mengisolasi variabel "on-prem vs cloud" (karena compute juga beda).
   - **Rekomendasi**: samakan spek core/RAM sedekat mungkin dengan host on-prem, supaya delta yang terukur mendekati murni efek platform (cloud networking/virtualisasi Azure) bukan efek ukuran mesin. Perlu dikonfirmasi sebelum `az aks create`.
2. **Cakupan Tahap 3**: apakah AKS perlu direplikasi untuk **kedua** kondisi (baseline tanpa ZT **dan** dengan Istio mTLS), atau hanya salah satu? Mengingat judul skripsi membandingkan AKS vs on-prem untuk trade-off Zero Trust, kemungkinan besar **perlu keduanya** (AKS-baseline dan AKS-mTLS) supaya matriks perbandingan 2×2 (on-prem/AKS × no-ZT/mTLS) lengkap. Runbook di bawah mencakup keduanya secara berurutan (Bagian 4 dan 5).
3. **Manajemen biaya**: AKS control plane gratis (tier Free), tapi node pool (VM) dan disk tetap kena biaya selama cluster hidup. Rencana: `az aks delete` atau `az aks stop` di antara sesi pengukuran supaya tidak idle-billing. Perlu cek kuota/limit subscription (mahasiswa/trial) sebelum provisioning.

## 1. Prasyarat

```bash
# Install Azure CLI (kalau belum ada)
curl -sL https://aka.ms/InstallAzureCLIDeb | sudo bash

az login
az account show   # pastikan subscription yang benar aktif
```

Perlu disiapkan sebelum mulai: nama resource group, region (pilih yang dekat/quota tersedia untuk VM size yang dipilih di Bagian 0).

## 2. Provisioning Cluster

```bash
RG=skripsi-aks-rg
LOCATION=southeastasia
CLUSTER=skripsi-aks

az group create --name $RG --location $LOCATION

# --node-count 1: single-node, menyamai topologi k3s single-node di on-prem
# --node-vm-size: ISI SESUAI KEPUTUSAN BAGIAN 0
az aks create \
  --resource-group $RG \
  --name $CLUSTER \
  --node-count 1 \
  --node-vm-size Standard_D6s_v5 \
  --network-plugin azure \
  --generate-ssh-keys

az aks get-credentials --resource-group $RG --name $CLUSTER
kubectl get nodes -o wide
```

**Catatan jaringan**: gunakan `--network-plugin azure` (Azure CNI), bukan kubenet — perlu diverifikasi bahwa traffic SCTP (N2/NGAP, port 38412) dan UDP (N3/GTP-U, RF-sim UERANSIM) tidak diblokir oleh NSG default AKS. Jalur ini seluruhnya intra-cluster (pod-to-pod dalam VNet yang sama), yang secara default diizinkan NSG AKS — tapi tetap perlu diverifikasi via test end-to-end (Bagian 4.6), karena ini titik kegagalan yang belum pernah diuji sebelumnya.

## 3. Instalasi Helm & Dependensi

Sama seperti on-prem (lihat [`tahap1-baseline.md`](tahap1-baseline.md)):

```bash
curl -fsSL -o get_helm.sh https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3
chmod 700 get_helm.sh && ./get_helm.sh
```

## 4. Deploy Stack Baseline (AKS, tanpa Zero Trust)

### 4.1 Siapkan values.yaml dengan fix yang sudah diketahui

Pakai [`configs/open5gs-values.yaml`](../configs/open5gs-values.yaml) dan [`configs/ueransim-gnb-values.yaml`](../configs/ueransim-gnb-values.yaml) dari repo ini apa adanya (sudah termasuk fix OP key dan konfigurasi `sd=0x111111`) — **jangan** mulai dari default chart, supaya tidak mengulang debugging kendala #1–#4 di [`tahap1-baseline.md`](tahap1-baseline.md#3-kendala-teknis--resolusi).

```bash
tail -n +2 configs/open5gs-values.yaml > /tmp/open5gs-values-aks.yaml   # buang header "COMPUTED VALUES:" kalau ada
tail -n +2 configs/ueransim-gnb-values.yaml > /tmp/ueransim-values-aks.yaml
```

### 4.2 Install Open5GS + UERANSIM

```bash
kubectl create namespace open5gs
helm install open5gs oci://registry-1.docker.io/gradiant/open5gs --version 2.2.0 -n open5gs -f /tmp/open5gs-values-aks.yaml
```

**Fix yang harus langsung diterapkan (diketahui dari Tahap 1, chart belum memperbaikinya sendiri):**

```bash
# Kendala #2 (tahap1-baseline.md): image mongodb hardcoded di init-container webui
kubectl patch deployment open5gs-webui -n open5gs --type='json' \
  -p='[{"op":"replace","path":"/spec/template/spec/initContainers/0/image","value":"bitnamilegacy/mongodb:4.4.15"}]'

# Kendala #4: hapus populate deployment setelah subscriber terverifikasi (cek dulu via mongo)
kubectl exec -n open5gs deploy/open5gs-mongodb -- mongo open5gs --quiet \
  --eval 'db.subscribers.find({}, {imsi:1, "security.k":1, "security.opc":1, _id:0}).forEach(printjson)'
kubectl delete deployment open5gs-populate -n open5gs
```

```bash
helm install ueransim-gnb oci://registry-1.docker.io/gradiant/ueransim-gnb --version 0.2.6 -n open5gs -f /tmp/ueransim-values-aks.yaml
```

### 4.3 Fix NSSF (kendala #4, tahap2-mtls.md)

Chart default `nssf.config.nsiList` tidak menyertakan `sd`, hanya `sst`. **Terapkan dari awal** (jangan tunggu sampai PDU Session gagal seperti di Tahap 2):

```bash
kubectl get configmap open5gs-nssf -n open5gs -o yaml > /tmp/nssf-cm.yaml
# edit manual: tambahkan baris "sd: \"0x111111\"" persis di bawah "sst: \"1\"" pada blok nsi:
kubectl apply -f /tmp/nssf-cm.yaml
kubectl rollout restart deployment/open5gs-nssf -n open5gs
```

### 4.4 Install monitoring

```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
kubectl create namespace monitoring
helm install kube-prometheus-stack prometheus-community/kube-prometheus-stack -n monitoring --version 88.1.3
```

### 4.5 Verifikasi attach sebelum ukur

```bash
kubectl logs -n open5gs deployment/ueransim-gnb-ues --tail=30 | grep -iE "registration|pdu session"
```

Harus muncul `Initial Registration is successful` dan `PDU Session establishment is successful` untuk kedua IMSI sebelum lanjut ke pengukuran.

### 4.6 Jalankan pengukuran baseline AKS

```bash
mkdir -p ~/skripsi-aks/results ~/skripsi-aks/scripts
cp scripts/measure_attach_latency.py ~/skripsi-aks/scripts/
# edit OUT_CSV di script ke path yang sesuai (atau symlink ~/skripsi -> ~/skripsi-aks kalau run dari mesin yang sama)
python3 ~/skripsi-aks/scripts/measure_attach_latency.py 30
```

Simpan hasil sebagai `results/attach_latency-aks-baseline.csv` di repo, tulis `reports/tahap3-aks-baseline.md` mengikuti struktur [`tahap1-baseline.md`](tahap1-baseline.md).

## 5. Tambah Istio mTLS (AKS)

Ikuti [`tahap2-istio-mtls.md`](tahap2-istio-mtls.md) Bagian 3 apa adanya, **dengan tiga fix yang sudah diketahui dari Tahap 2 diterapkan proaktif** (bukan ditemukan lagi lewat trial-and-error):

1. **Rename port Service SBI ke `http2-*`** sebelum restart NF — lakukan di awal, bukan setelah gagal:
   ```bash
   for nf in amf ausf bsf nrf nssf pcf scp smf udm udr; do
     kubectl patch svc open5gs-$nf-sbi -n open5gs --type='json' \
       -p='[{"op":"replace","path":"/spec/ports/0/name","value":"http2-sbi"}]'
   done
   ```
2. **Gunakan PeerAuthentication PERMISSIVE dari awal**, bukan STRICT — karena root cause-nya (Open5GS SBI discovery berbasis pod IP langsung, bukan nama Service K8s) adalah masalah arsitektur Open5GS itu sendiri, kemungkinan besar **tetap terjadi di AKS** juga. Pakai langsung [`configs/istio-peerauthentication.yaml`](../configs/istio-peerauthentication.yaml) dari repo ini (sudah PERMISSIVE). Kalau ternyata ingin coba STRICT lagi di AKS (mis. untuk verifikasi apakah perilaku sama), silakan, tapi ekspektasikan kegagalan yang sama (`filter_chain_not_found`) sampai root cause discovery-nya diperbaiki di level Open5GS config.
3. **Urutan restart wajib**: AMF (dan NF SBI lain) dulu → **baru** restart pod gNB manual setelahnya (UERANSIM tidak auto-reconnect NGAP). Jangan lupa tunggu ~90 detik setelah gNB restart sebelum tes attach, untuk memastikan asosiasi SCTP stabil.

### 5.1 Jalankan pengukuran mTLS AKS

Sama seperti Bagian 4.6, simpan sebagai `results/attach_latency-aks-mtls.csv`, tulis `reports/tahap3-aks-mtls.md`.

## 6. Rencana Analisis (4 kondisi)

Setelah keempat dataset lengkap (on-prem baseline, on-prem mTLS, AKS baseline, AKS mTLS):

- Bandingkan overhead mTLS **dalam tiap platform** (on-prem: Tahap1 vs Tahap2; AKS: Tahap3-baseline vs Tahap3-mTLS) — sudah ada template di [`tahap2-mtls.md`](tahap2-mtls.md) Bagian 5 (Mann-Whitney U, rank-biserial effect size).
- Bandingkan **platform murni** (on-prem baseline vs AKS baseline; on-prem mTLS vs AKS mTLS) — ini axis baru yang belum pernah dihitung, jawaban utama untuk pertanyaan riset "AKS vs on-prem".
- Sajikan sebagai matriks 2×2 di bab hasil skripsi: baris = {on-prem, AKS}, kolom = {tanpa ZT, dengan mTLS}.

## 7. Selanjutnya

Tahap 4: sweep beban UE (multiple concurrent UE / iterasi lebih cepat) untuk uji hipotesis crossover / tail-latency (p95/p99) — kemungkinan besar dijalankan di kedua platform (on-prem & AKS) untuk melihat apakah urutan overhead berubah di beban tinggi.
