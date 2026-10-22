"""One-time guard for an already-loaded legacy runner; preflight only."""
import csv,json,sys,time
from pathlib import Path
sys.path.insert(0,'/home/dean/skripsi/scripts')
import run_onprem_load_sweep as base
out=Path('/home/dean/skripsi/results/variance_mitigation_20261007_retry_1018')
deadline=time.monotonic()+900
while time.monotonic()<deadline:
    raw=out/'01_original'/'ue_raw.csv'
    if raw.exists() and any(r['condition']=='sbi_mtls_permissive' for r in csv.DictReader(raw.open())):
        print('Measured mTLS already begun; refusing any pod mutation',flush=True); break
    data=json.loads(base.kubectl('-n','open5gs','get','pods','-l','app.kubernetes.io/component=gnb','-o','json'))['items']
    pods=[p for p in data if not p['metadata'].get('deletionTimestamp')]
    if len(pods)==1 and pods[0]['metadata']['name']!='ueransim-gnb-7596db45d6-dgvvh':
        name=pods[0]['metadata']['name']
        try: base.wait_amf_endpoint_stable(timeout=3)
        except TimeoutError:
            time.sleep(2); continue
        time.sleep(2)
        text=base.kubectl('-n','open5gs','logs',name,check=False)
        if 'NG Setup procedure is successful' not in text:
            time.sleep(2); continue
        if 'Association terminated for AMF' in text:
            (out/'artifacts'/'mtls_gnb_amf_termination_race.log').write_text(text)
            print('Draining AMF association loss observed before measured mTLS; stable AMF now verified; recreating gNB '+name,flush=True)
            base.kubectl('-n','open5gs','delete','pod',name,'--wait=false')
            print('Preflight correction done; warm-up remains excluded.',flush=True)
        else:
            print('Stable AMF and gNB association verified; no mutation needed.',flush=True)
        break
    time.sleep(2)
else: print('Guard timeout; no mutation performed.',flush=True)
