# Instruksi Pengukuran Tambahan — Validasi Pareto (Bab 3.7)

Untuk dijalankan langsung oleh peneliti di mesin yang punya akses `kubectl` ke
cluster (bukan oleh Claude Code — environment ini tidak punya akses cluster).
Dua bagian independen: **Bagian A** (coverage %, cluster kondisi mTLS yang
sudah aktif sekarang, tidak perlu ubah apa-apa) dan **Bagian B** (ablasi UPF,
perlu toggle konfigurasi mesh sementara). Kerjakan A dulu, B belakangan (beda
sesi juga tidak masalah).

---

## Bagian A — Security Coverage Ratio (baris (a) Tabel 3.2)

Cluster harus dalam kondisi mTLS aktif seperti biasa (tidak perlu diubah).

```bash
cd ~/skripsi
mkdir -p logs

# Pastikan UE masih attach (trafik SBI mengalir normal) sebelum capture
kubectl logs -n open5gs deployment/ueransim-gnb-ues --tail=15 | grep -iE "registration|pdu session"
```

```bash
# 1. Picu beberapa siklus attach supaya ada trafik SBI representatif selama
#    jendela log yang mau diambil. JANGAN pakai scripts/measure_attach_latency.py
#    di sini -- OUT_CSV di script itu hardcoded ke results/attach_latency.csv
#    TANPA label, dan file itu sudah berisi data Tahap 2 asli yang dipakai
#    untuk angka 193,8%/195,1% di Bab 5. Menjalankannya ulang akan MENIMPA
#    data itu. Cukup restart pod UE manual beberapa kali (tidak menulis CSV
#    apa pun):
for i in 1 2 3 4 5; do
  kubectl delete pod -n open5gs -l app.kubernetes.io/component=ues --wait=false
  sleep 20
  kubectl logs -n open5gs deployment/ueransim-gnb-ues --tail=15 | grep -iE "registration|pdu session"
done
```
*(Screenshot: 5x log "Initial Registration is successful" & "PDU Session establishment is successful")*

```bash
# 2. SEGERA setelah langkah 1 selesai, ambil access log istio-proxy
#    tiap NF SBI untuk jendela 5 menit terakhir (mencakup langkah 1 di atas)
for nf in amf ausf bsf nrf nssf pcf scp smf udm udr; do
  kubectl logs -n open5gs deployment/open5gs-$nf -c istio-proxy --since=5m \
    > logs/$nf.log
done
```
*(Screenshot: output `ls -la logs/` menunjukkan 10 file .log dengan ukuran > 0)*

```bash
# 3. Analisis
python3 scripts/analyze_envoy_coverage.py logs/*.log
```
*(Screenshot: output ringkasan "Security Coverage Ratio: XX.X%" -- ini yang dicopy ke Tabel 3.2)*

**Catatan interpretasi:** kalau angkanya jauh dari 100%, itu **konsisten dengan temuan** Sub-bab 5.4.1 (jalur AMF→SCP→AUSF tetap plaintext via PassthroughCluster) — bukan indikasi ada yang salah dengan pengukuran. Kalau angkanya persis 0% atau 100%, curigai dulu kemungkinan salah label log (mis. cluster sedang dalam kondisi baseline tanpa mTLS) sebelum dipakai di naskah.

---

## Bagian B — Ablasi UPF-in-Mesh (baris (c) Tabel 3.2)

**Tujuan:** ukur throughput saat UPF DIPAKSA masuk cakupan mesh (melanggar
Langkah 2 kerangka keputusan Bab 3), untuk dibandingkan dengan Tabel 5.3/5.6
(UPF dikecualikan, kondisi normal penelitian ini).

⚠️ Ini mengubah konfigurasi cluster sementara. Ikuti Bagian C di bawah untuk
mengembalikan ke kondisi normal — jangan skip.

```bash
# 1. Aktifkan sidecar injection pada UPF (saat ini dikecualikan, lihat
#    Sub-bab 4.2.3 / Tabel 4.2)
kubectl patch deployment open5gs-upf -n open5gs -p \
  '{"spec":{"template":{"metadata":{"annotations":{"sidecar.istio.io/inject":null}}}}}'
kubectl rollout status deployment/open5gs-upf -n open5gs --timeout=120s
kubectl get pods -n open5gs -l app.kubernetes.io/name=open5gs-upf
```
*(Screenshot: pod UPF sekarang `2/2 READY`, bukan `1/1`)*

```bash
# 2. UPF butuh port N3 (GTP-U, UDP 2152) dan N4 (PFCP, UDP 8805) dikecualikan
#    dari intersepsi Envoy -- Envoy tidak bisa proxy protokol non-HTTP ini,
#    kalau tidak dikecualikan throughput akan RUSAK bukan cuma melambat
#    (lihat catatan Tahap 3 soal ini di reports/tahap3-aks-plan.md kendala
#    khusus AKS). Ini SATU-SATUNYA pengecualian port yang diberikan --
#    intinya di sini adalah "UPF ikut mesh" tapi traffic data-plane murni
#    tetap harus bisa lewat.
kubectl patch deployment open5gs-upf -n open5gs -p \
  '{"spec":{"template":{"metadata":{"annotations":{
    "traffic.sidecar.istio.io/excludeInboundPorts":"2152,8805",
    "traffic.sidecar.istio.io/excludeOutboundPorts":"2152,8805"
  }}}}}'
kubectl rollout status deployment/open5gs-upf -n open5gs --timeout=120s
```

```bash
# 3. Restart gNB + UE (asosiasi NGAP putus tiap topologi berubah, sama
#    seperti kendala #1 Tahap 2 -- lihat Sub-bab 4.4.2)
kubectl delete pod -n open5gs -l app.kubernetes.io/component=gnb --wait=false
sleep 90
kubectl delete pod -n open5gs -l app.kubernetes.io/component=ues --wait=false
sleep 20
kubectl logs -n open5gs deployment/ueransim-gnb-ues --tail=15 | grep -iE "registration|pdu session"
```
*(Screenshot: "Initial Registration is successful" & "PDU Session establishment is successful")*

```bash
# 4. Ukur throughput (metodologi identik Sub-bab 4.5.2/5.1.3, 10 iterasi)
python3 scripts/measure_throughput.py 10 upf-in-mesh
```
*(Screenshot: ringkasan rata-rata Mbps di akhir -- bandingkan ke Tabel 5.3 `throughput_mtls.csv`/`throughput_no-zt.csv`)*

```bash
# 5. (opsional, sama seperti Bagian A) ambil access log UPF buat cek
#    apakah trafik N3/N6 ikut ter-mTLS atau tetap plaintext -- relevan
#    untuk narasi interpretasi baris (c), bukan untuk angka Tabel 3.2 sumbu
#    cakupan (yang fokusnya tetap SBI)
kubectl logs -n open5gs deployment/open5gs-upf -c istio-proxy --since=5m > logs/upf.log
```

---

## Bagian C — WAJIB: Kembalikan UPF ke Kondisi Normal (dikecualikan dari mesh)

Jangan lupa, meski cuma buat eksperimen sekali. Kondisi normal penelitian ini
adalah UPF **di luar** mesh (Sub-bab 4.2.3).

```bash
kubectl patch deployment open5gs-upf -n open5gs -p \
  '{"spec":{"template":{"metadata":{"annotations":{"sidecar.istio.io/inject":"false"}}}}}'
kubectl rollout status deployment/open5gs-upf -n open5gs --timeout=120s
kubectl get pods -n open5gs -l app.kubernetes.io/name=open5gs-upf
```
*(Screenshot: UPF kembali `1/1 READY`)*

```bash
kubectl delete pod -n open5gs -l app.kubernetes.io/component=gnb --wait=false
sleep 90
kubectl delete pod -n open5gs -l app.kubernetes.io/component=ues --wait=false
sleep 20
kubectl logs -n open5gs deployment/ueransim-gnb-ues --tail=15 | grep -iE "registration|pdu session"
```
*(Screenshot final: cluster kembali normal, UPF di luar mesh, attach sukses)*

---

## Setelah Selesai

Kasih tau saya hasilnya (angka Security Coverage Ratio dari Bagian A, dan
ringkasan Mbps dari Bagian B), saya akan:
1. Isi Tabel 3.2 baris (a) dan (c) dengan angka asli, ganti placeholder.
2. Tulis ulang paragraf analisis Sub-bab 3.7 yang menyimpulkan status
   dominansi baris (c) berdasarkan angka yang didapat.
3. Hapus paragraf "Catatan implementasi" (italic) di Sub-bab 3.7 karena
   sudah tidak relevan setelah angka terisi.
