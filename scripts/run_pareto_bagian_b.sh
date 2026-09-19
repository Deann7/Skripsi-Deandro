#!/usr/bin/env bash
# Ulang KHUSUS Bagian B + C dari reports/tahap3d-instruksi-validasi-pareto.md
# (Bagian A sudah berhasil sebelumnya -> results/envoy_coverage_summary.txt).
# Perbaikan dari run pertama: pastikan pod iperf3-server ada & Ready dulu
# sebelum ukur throughput.
#
#   cd ~/skripsi && bash scripts/run_pareto_bagian_b.sh
set -uo pipefail

cd "$(dirname "$0")/.."
mkdir -p logs results
TS="$(date +%Y%m%d-%H%M%S)"
RUNLOG="results/pareto_bagian_b_run_${TS}.log"
exec > >(tee -a "$RUNLOG") 2>&1

NS=open5gs
UE_LABEL="app.kubernetes.io/component=ues"
GNB_LABEL="app.kubernetes.io/component=gnb"
UPF_LABEL="app.kubernetes.io/component=upf"

upf_state="unknown"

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
  echo "Log lengkap run ini tersimpan di: $RUNLOG"
}
trap cleanup EXIT

echo "########################################################"
echo "# Pre-flight: pastikan iperf3-server ada & Ready"
echo "########################################################"
if ! kubectl get pod iperf3-server -n "$NS" >/dev/null 2>&1; then
  echo "iperf3-server tidak ada, deploy dari iperf3-server.yaml ..."
  kubectl apply -f iperf3-server.yaml
fi
kubectl wait --for=condition=Ready pod/iperf3-server -n "$NS" --timeout=60s
kubectl get pod iperf3-server -n "$NS"

echo
echo "--- Cek cluster masih dalam kondisi normal sebelum mulai ---"
kubectl get pods -n "$NS"
sleep 5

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
echo "Bagian B selesai. Bagian C (cleanup) akan berjalan otomatis sekarang..."
