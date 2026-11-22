"""Salin konfigurasi dan cuplikan audit. Nilai autentikasi lab disamarkan."""
import csv
import re
from pathlib import Path

out = Path(__file__).resolve().parent
root = out.parent
rules = re.compile(r'(?im)^([ \t]*(?:key|op|opc|ki|password|token|secretKey|privateKey)[ \t]*:[ \t]*).+$')
hexes = re.compile(r'\b[0-9a-fA-F]{32}\b')
copied = [
    'configs/open5gs-values.yaml','open5gs-values-install.yaml','configs/open5gs-values-aks.yaml',
    'configs/ueransim-gnb-values.yaml','ueransim-gnb-values-install.yaml','configs/ueransim-gnb-values-aks.yaml',
    'configs/istio-peerauthentication.yaml','iperf3-server.yaml','configs/iperf3-server-aks.yaml',
    *(f'scripts/{name}{suffix}.py' for name in
      ('measure_attach_latency','measure_throughput','measure_resource_usage') for suffix in ('','_aks')),
    'scripts/run_onprem_load_sweep.py',
]
for rel in copied:
    src = root / rel
    text = rules.sub(r'\1"<REDACTED_LAB_VALUE>"', src.read_text())
    text = hexes.sub('REDACTED_LAB_HEX', text)
    (out/'config'/src.name).write_text(text)
(out/'config'/'asal_berkas.txt').write_text('\n'.join(copied)+'\n')

historical = root/'reports/tahap2-istio-mtls.md'
lines = historical.read_text().splitlines()
(out/'config'/'anotasi_tahap2_excerpt.txt').write_text(
    'SUMBER: reports/tahap2-istio-mtls.md, bagian 3.3. Cuplikan historis.\n\n'+'\n'.join(lines[43:70])+'\n')
p = root/'results/load_sweep_raw_20260922-130816.csv'
with p.open(newline='') as f:
    reader=csv.DictReader(f)
    first=next(reader)
    first['imsi']='IMSI-lab-001'
    extract=out/'log_contoh'/'baseline_1ue_run01_record.csv'
    with extract.open('w',newline='') as g:
        writer=csv.DictWriter(g,reader.fieldnames)
        writer.writeheader()
        writer.writerow(first)
sack=root/'results/causal_trace_sctp_socket_delay_20261020'
for rel in ('socket_intervention.json','socket_after_all_campaigns.json',
            'campaign_8ue_mtls_20ms_retry01/socket_set_200.json',
            'spike_packet_timing_excerpt.txt'):
    p=sack/rel
    (out/'log_contoh'/p.name).write_text(p.read_text())
