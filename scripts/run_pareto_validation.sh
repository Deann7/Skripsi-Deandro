#!/usr/bin/env bash
# Runbook otomatis untuk reports/tahap3d-instruksi-validasi-pareto.md
# Jalankan LANGSUNG di terminalmu sendiri (butuh akses kubectl ke cluster on-prem):
#
#   cd ~/skripsi && bash scripts/run_pareto_validation.sh
#
# Bagian A -> B -> C dijalankan berurutan. Bagian C (kembalikan UPF ke
# kondisi normal) DIJAMIN selalu jalan lewat trap EXIT, bahkan kalau ada
# langkah yang gagal di tengah jalan atau kamu Ctrl+C.
set -uo pipefail

cd "$(dirname "$0")/.."
mkdir -p logs results
TS="$(date +%Y%m%d-%H%M%S)"
RUNLOG="results/pareto_validation_run_${TS}.log"
exec > >(tee -a "$RUNLOG") 2>&1

NS=open5gs
UE_LABEL="app.kubernetes.io/component=ues"
GNB_LABEL="app.kubernetes.io/component=gnb"
UPF_LABEL="app.kubernetes.io/name=open5gs-upf"

upf_state="unknown"   # dipakai trap untuk tahu perlu cleanup atau tidak

cleanup() {
  if [ "$upf_state" = "in-mesh" ]; then
    echo
    echo "=== [Bagian C - trap cleanup] Mengembalikan UPF ke kondisi normal (di luar mesh) ==="
    kubectl patch deployment open5gs-upf -n "$NS" -p \
      '{"spec":{"template":{"metadata":{"annotations":{"sidecar.istio.io/inject":"false"}}}}}'
    kubectl rollout status deployment/open5gs-upf -n "$NS" --timeout=120s
    kubectl get pods -n "$NS" -l "$UPF_LABEL"

    kubectl delete pod -n "$NS" -l "$GNB_LABEL" --wait=false
    sleep 90
    kubectl delete pod -n "$NS" -l "$UE_LABEL" --wait=false
    sleep 20
    echo "--- Verifikasi attach setelah cleanup ---"
    kubectl logs -n "$NS" deployment/ueransim-gnb-ues --tail=15 | grep -iE "registration|pdu session" || true
    echo "=== Bagian C selesai. UPF harus 1/1 READY di atas. ==="
  else
    echo
    echo "(Bagian C dilewati: UPF tidak pernah dipatch masuk mesh pada run ini.)"
  fi
  echo
  echo "Log lengkap run ini tersimpan di: $RUNLOG"
}
trap cleanup EXIT

echo "########################################################"
echo "# Pre-check: kondisi cluster sebelum mulai"
echo "########################################################"
kubectl get nodes
kubectl get pods -n "$NS"
echo
echo ">>> Cek manual: semua NF SBI (amf,ausf,bsf,nrf,nssf,pcf,scp,smf,udm,udr) harus 2/2 READY."
echo ">>> Tekan Ctrl+C sekarang dalam 10 detik kalau ada yang TIDAK sehat."
sleep 10

echo
echo "########################################################"
echo "# BAGIAN A - Security Coverage Ratio"
echo "########################################################"
kubectl logs -n "$NS" deployment/ueransim-gnb-ues --tail=15 | grep -iE "registration|pdu session" || true

echo
echo "--- [A.1] Memicu 5x siklus attach (restart pod UE manual, TIDAK memakai measure_attach_latency.py) ---"
for i in 1 2 3 4 5; do
  echo "[siklus $i/5]"
  kubectl delete pod -n "$NS" -l "$UE_LABEL" --wait=false
  sleep 20
  kubectl logs -n "$NS" deployment/ueransim-gnb-ues --tail=15 | grep -iE "registration|pdu session" || true
done

echo
echo "--- [A.2] Mengambil access log istio-proxy 10 NF SBI (jendela 5 menit terakhir) ---"
for nf in amf ausf bsf nrf nssf pcf scp smf udm udr; do
  kubectl logs -n "$NS" deployment/open5gs-"$nf" -c istio-proxy --since=5m > logs/"$nf".log
done
ls -la logs/*.log

echo
echo "--- [A.3] Analisis coverage ---"
python3 scripts/analyze_envoy_coverage.py logs/*.log | tee results/envoy_coverage_summary.txt

COVERAGE=$(grep "Security Coverage Ratio" results/envoy_coverage_summary.txt | grep -oE '[0-9]+\.[0-9]+')
echo
if [ "$COVERAGE" = "0.0" ] || [ "$COVERAGE" = "100.0" ]; then
  echo "!!! PERINGATAN: Security Coverage Ratio persis ${COVERAGE}% - curigai salah label log"
  echo "!!! (lihat 'Catatan interpretasi' di reports/tahap3d-instruksi-validasi-pareto.md)."
  echo "!!! Bagian B TETAP akan lanjut, tapi JANGAN pakai angka Bagian A ini di naskah"
  echo "!!! sebelum kamu verifikasi manual."
fi

echo
echo "########################################################"
echo "# BAGIAN B - Ablasi UPF-in-Mesh"
echo "########################################################"

echo "--- [B.1] Aktifkan sidecar injection pada UPF ---"
kubectl patch deployment open5gs-upf -n "$NS" -p \
  '{"spec":{"template":{"metadata":{"annotations":{"sidecar.istio.io/inject":null}}}}}'
upf_state="in-mesh"
kubectl rollout status deployment/open5gs-upf -n "$NS" --timeout=120s
kubectl get pods -n "$NS" -l "$UPF_LABEL"

echo
echo "--- [B.2] Kecualikan port N3/N4 (GTP-U 2152, PFCP 8805) dari intersepsi Envoy ---"
kubectl patch deployment open5gs-upf -n "$NS" -p \
  '{"spec":{"template":{"metadata":{"annotations":{
    "traffic.sidecar.istio.io/excludeInboundPorts":"2152,8805",
    "traffic.sidecar.istio.io/excludeOutboundPorts":"2152,8805"
  }}}}}'
kubectl rollout status deployment/open5gs-upf -n "$NS" --timeout=120s

echo
echo "--- [B.3] Restart gNB + UE (asosiasi NGAP putus tiap topologi berubah) ---"
kubectl delete pod -n "$NS" -l "$GNB_LABEL" --wait=false
sleep 90
kubectl delete pod -n "$NS" -l "$UE_LABEL" --wait=false
sleep 20
kubectl logs -n "$NS" deployment/ueransim-gnb-ues --tail=15 | grep -iE "registration|pdu session" || true

echo
echo "--- [B.4] Ukur throughput (10 iterasi, label upf-in-mesh) ---"
python3 scripts/measure_throughput.py 10 upf-in-mesh

echo
echo "--- [B.5] (opsional) access log UPF untuk cek N3/N6 plaintext/mTLS ---"
kubectl logs -n "$NS" deployment/open5gs-upf -c istio-proxy --since=5m > logs/upf.log || true

echo
echo "Bagian A dan B selesai. Bagian C (cleanup) akan berjalan otomatis sekarang..."
# trap cleanup EXIT akan mengeksekusi Bagian C di sini
