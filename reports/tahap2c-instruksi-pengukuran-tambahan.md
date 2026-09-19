# Instruksi Pengukuran Tambahan — Throughput & CPU/RAM Baseline

Untuk dijalankan langsung oleh peneliti (bukan otomatis) supaya ada tangkapan layar (screenshot) sebagai bukti pengujian di laporan. Jalankan berurutan: **Tahap A → B → C**. Semua command dijalankan dari `~/skripsi` di terminal laptop (bukan Claude Code).

Sebelum mulai, buka **terminal kedua** dan biarkan port-forward Prometheus jalan terus di situ:

```bash
kubectl port-forward -n monitoring svc/kube-prometheus-stack-prometheus 9090:9090
```
*(Screenshot: terminal ini menampilkan "Forwarding from 127.0.0.1:9090")*

---

## Tahap A — Throughput kondisi mTLS (cluster saat ini, jangan diubah dulu)

Cluster sekarang sudah dalam kondisi Istio mTLS aktif — langsung ukur.

```bash
cd ~/skripsi

# 1. Deploy iperf3 server (kalau belum ada)
kubectl run iperf3-server -n open5gs --image=networkstatic/iperf3 --restart=Always --port=5201 --labels="app=iperf3-server" -- -s
kubectl expose pod iperf3-server -n open5gs --port=5201 --target-port=5201 --name=iperf3-server
sleep 15
kubectl get pod iperf3-server -n open5gs
```
*(Screenshot: pod `iperf3-server` status `2/2 Running`)*

```bash
# 2. Pastikan UE masih attach (opsional tapi disarankan sebelum test)
kubectl logs -n open5gs deployment/ueransim-gnb-ues --tail=15 | grep -iE "registration|pdu session"
```
*(Screenshot: log menunjukkan "Initial Registration is successful" & "PDU Session establishment is successful")*

```bash
# 3. Jalankan pengukuran throughput (10 iterasi x 10 detik)
python3 scripts/measure_throughput.py 10 mtls
```
*(Screenshot: output tiap iterasi + ringkasan rata-rata Mbps di akhir — ini yang paling penting buat laporan)*

```bash
# 4. Ukur CPU/RAM di kondisi mTLS ini juga (sekalian, di terminal port-forward masih jalan)
python3 scripts/measure_resource_usage.py 10 mtls
```
*(Screenshot: tabel CPU/RAM per pod)*

---

## Tahap B — Baseline tanpa Zero Trust (matikan sementara sidecar Istio)

```bash
# 1. Exclude semua NF SBI dari mesh (matikan sidecar)
for nf in amf ausf bsf nrf nssf pcf scp smf udm udr; do
  kubectl patch deployment open5gs-$nf -n open5gs -p \
    '{"spec":{"template":{"metadata":{"annotations":{"sidecar.istio.io/inject":"false"}}}}}'
done
```
*(Screenshot: output 10 baris "deployment.apps/open5gs-xxx patched")*

```bash
# 2. Tunggu rollout selesai, verifikasi semua NF sekarang 1/1 (tanpa istio-proxy)
kubectl rollout status deployment -n open5gs --timeout=120s
kubectl get pods -n open5gs
```
*(Screenshot: semua pod `open5gs-*` menunjukkan `1/1` READY, bukan `2/2`)*

```bash
# 3. WAJIB: restart gNB (asosiasi NGAP putus tiap kali AMF restart, tidak auto-reconnect)
kubectl delete pod -n open5gs -l app.kubernetes.io/component=gnb --wait=false
sleep 90
kubectl logs -n open5gs deployment/ueransim-gnb --tail=5
```
*(Screenshot: log gNB menunjukkan "NG Setup procedure is successful")*

```bash
# 4. Restart UE, verifikasi attach masih sukses tanpa mTLS
kubectl delete pod -n open5gs -l app.kubernetes.io/component=ues --wait=false
sleep 20
kubectl logs -n open5gs deployment/ueransim-gnb-ues --tail=15 | grep -iE "registration|pdu session"
```
*(Screenshot: "Initial Registration is successful" & "PDU Session establishment is successful")*

```bash
# 5. Ukur CPU/RAM baseline (tanpa Istio)
python3 scripts/measure_resource_usage.py 10 no-zt
```
*(Screenshot: tabel CPU/RAM per pod — bandingkan dengan hasil Tahap A langkah 4)*

```bash
# 6. Ukur throughput baseline (tanpa Istio) — untuk konfirmasi hipotesis bahwa
#    throughput data-plane TIDAK terpengaruh mTLS (karena UPF di luar mesh)
python3 scripts/measure_throughput.py 10 no-zt
```
*(Screenshot: ringkasan rata-rata Mbps — bandingkan dengan Tahap A langkah 3)*

---

## Tahap C — Kembalikan ke kondisi mTLS (WAJIB, jangan skip)

```bash
# 1. Re-enable sidecar injection
for nf in amf ausf bsf nrf nssf pcf scp smf udm udr; do
  kubectl patch deployment open5gs-$nf -n open5gs -p \
    '{"spec":{"template":{"metadata":{"annotations":{"sidecar.istio.io/inject":null}}}}}'
done

# AMF butuh exclude port N2 lagi (annotation ini terhapus saat patch di atas kalau ikut ter-null-kan;
# cek dulu apakah masih ada sebelum lanjut)
kubectl get deployment open5gs-amf -n open5gs -o jsonpath='{.spec.template.metadata.annotations}'
```
*(Screenshot: pastikan `traffic.sidecar.istio.io/excludeInboundPorts` & `excludeOutboundPorts` masih `"38412"` — kalau hilang, jalankan ulang patch dari `reports/tahap2-istio-mtls.md` Bagian 3.3)*

```bash
kubectl rollout restart deployment -n open5gs \
  open5gs-amf open5gs-ausf open5gs-bsf open5gs-nrf open5gs-nssf open5gs-pcf open5gs-scp open5gs-smf open5gs-udm open5gs-udr
kubectl rollout status deployment -n open5gs --timeout=180s
kubectl get pods -n open5gs
```
*(Screenshot: NF SBI kembali `2/2` READY)*

```bash
# 2. Restart gNB lalu UE lagi, verifikasi attach sukses dengan mTLS aktif
kubectl delete pod -n open5gs -l app.kubernetes.io/component=gnb --wait=false
sleep 90
kubectl delete pod -n open5gs -l app.kubernetes.io/component=ues --wait=false
sleep 20
kubectl logs -n open5gs deployment/ueransim-gnb-ues --tail=15 | grep -iE "registration|pdu session"
```
*(Screenshot final: cluster kembali normal di kondisi mTLS, siap dipakai lagi kapan-kapan)*

---

## Setelah Selesai

Kasih tau saya kalau semua tahap sudah dijalankan (atau kalau ada langkah yang error/hasilnya aneh) — saya akan:
1. Hitung statistik (mean, uji Mann-Whitney U) dari `results/throughput_mtls.csv`, `results/throughput_no-zt.csv`, `results/resource_usage_mtls.json`, `results/resource_usage_no-zt.json`
2. Update `reports/tahap2-mtls.md` dan `naskah/bab1-pendahuluan.md` (Ruang Lingkup) dengan data lengkap
3. Push semua ke GitHub
