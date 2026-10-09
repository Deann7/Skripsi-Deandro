#!/usr/bin/env python3
"""Time-stamped simulator CPU/RAM directly from K3s CRI (no metrics delay)."""
import argparse,csv,json,os,subprocess,time
from datetime import datetime,timezone
from pathlib import Path
p=argparse.ArgumentParser(); p.add_argument('study',type=Path); args=p.parse_args()
output=args.study/'artifacts'/'ueransim_cri_timeseries.csv'
fields=['sampled_at_utc','cri_cpu_timestamp_ns','pod','container','container_id','cpu_millicores','cpu_core_nanoseconds','working_set_mib','rss_mib','cpu_psi_some_total_ns']
started=time.monotonic()
with output.open('x',newline='') as f:
    w=csv.DictWriter(f,fieldnames=fields); w.writeheader()
    while time.monotonic()-started<3600:
        state=json.loads((args.study/'treatment_state.json').read_text())
        if state['status'] in ('completed','failed'): break
        try:
            data=json.loads(subprocess.check_output(['k3s','crictl','stats','-o','json'],text=True,timeout=20))
            sampled=datetime.now(timezone.utc).isoformat(timespec='milliseconds')
            for item in data.get('stats',[]):
                attrs=item['attributes']; labels=attrs.get('labels',{}); name=attrs.get('metadata',{}).get('name')
                if labels.get('io.kubernetes.pod.namespace')!='open5gs' or name not in ('ues','gnodeb'): continue
                cpu=item.get('cpu',{}); memory=item.get('memory',{})
                def value(source,key,scale=1):
                    data=source.get(key,{}).get('value'); return float(data)/scale if data is not None else ''
                row=[sampled,cpu.get('timestamp',''),labels.get('io.kubernetes.pod.name'),name,attrs['id'],
                     value(cpu,'usageNanoCores',1000000),value(cpu,'usageCoreNanoSeconds'),
                     value(memory,'workingSetBytes',1048576),value(memory,'rssBytes',1048576),cpu.get('psi',{}).get('Some',{}).get('Total','')]
                w.writerow(dict(zip(fields,row)))
            f.flush()
        except Exception as exc:
            with (args.study/'artifacts'/'cri_sampling_errors.log').open('a') as log: log.write(str(exc)+'\n')
        time.sleep(.5)
os.chown(output,1000,1000)
