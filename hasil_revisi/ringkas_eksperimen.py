"""Ringkas hasil E1–E3 dari data UE dan packet capture lokal."""
import argparse
import csv
import json
import re
import subprocess
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import median, stdev
import random

from audit_data import B, SEED, ci, nearest, read

def write_rows(root,name, rows, fields=None):
    if fields is None:
        fields=list(rows[0])
    with (root/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fields)
        w.writeheader()
        w.writerows(rows)

def packet_gaps(pcap, details):
    decoded=subprocess.run(['tcpdump','-tt','-nn','-r',str(pcap),'sctp port 38412'],
                           check=True,text=True,capture_output=True).stdout
    amf=f"{details['amf_ip']}.38412"
    gnb=f"{details['gnb_ip']}.{details['gnb_port']}"
    line_re=re.compile(r'^(\d+\.\d+)\s+.*?\bIP\s+(\S+) > (\S+):.*?(\[.*)$')
    packets={}
    sacks=[]
    for line in decoded.splitlines():
        m=line_re.match(line)
        if not m: continue
        stamp,src,dst,detail=m.groups()
        timestamp=round(float(stamp)*1_000_000)
        if src==gnb and dst==amf:
            for tsn in re.findall(r'\[DATA\][^\[\n]*\[TSN: (\d+)\]',detail):
                packets.setdefault(int(tsn),timestamp)
        elif src==amf and dst==gnb:
            sacks += [(timestamp,int(tsn)) for tsn in re.findall(r'\[SACK\] \[cum ack (\d+)\]',detail)]
    events=[]
    for tsn, when in packets.items():
        ack=next(((sent,cum) for sent,cum in sacks if sent>=when and (cum-tsn)%2**32<2**31), None)
        if ack is None: continue
        sent,cum=ack
        if sent-when>1_000_000:
            continue
        events.append((tsn,when,sent,cum,round((sent-when)/1000,3)))
    return events

def text_utc(us):
    return datetime.fromtimestamp(us/1_000_000,tz=timezone.utc).isoformat()

def log_pdu_windows(path, row_list):
    """Timestamp CRI dipakai untuk overlap temporal dengan capture host."""
    times=defaultdict(dict)
    tags=re.compile(r'\[(?:(\d+)\|)?(?:nas)\] \[\w+\] (.*)$')
    for line in path.read_text(errors='replace').splitlines():
        match=tags.search(line)
        if match is None: continue
        ue,text=match.groups()
        if ue is None:
            if len(row_list)!=1: continue
            ue=row_list[0]['ue_id']
        key=next((k for k, token in [
            ('reg_complete','Sending Registration Complete'),
            ('pdu_request','Sending PDU Session Establishment Request'),
            ('pdu_success','PDU Session establishment is successful'),
        ] if token in text),None)
        if key is not None:
            stamp=line.split(' ',1)[0]
            stamp=re.sub(r'(\.\d{6})\d+',r'\1',stamp)
            parsed=datetime.fromisoformat(stamp.replace('Z','+00:00'))
            times[ue].setdefault(key,parsed)
    return times

def overlap_candidates(rows, run_path, packets):
    if not packets or not (run_path/'ue.log').exists(): return []
    timers=log_pdu_windows(run_path/'ue.log', rows)
    candidates=[]
    for r in rows:
        if r['sukses']!='1' or float(r['pdu_ms'])<200: continue
        times=timers.get(r['ue_id'],{})
        a,b=(times.get(k) for k in ('pdu_request','pdu_success'))
        if a is None or b is None: continue
        lo,hi=round(a.timestamp()*1_000_000),round(b.timestamp()*1_000_000)
        hits=[(tsn,start,end,gap) for tsn,start,end,_,gap in packets if
              gap>=190 and start>=lo-15_000 and end<=hi+15_000 and end>=lo]
        for tsn,start,end,gap in hits:
            candidates.append(dict(kampanye=r['kampanye'],blok=r['blok'],run_id=r['run_id'],ue_id=r['ue_id'],
               pdu_ms=r['pdu_ms'],ue_reg_complete_utc=times['reg_complete'].astimezone(timezone.utc).isoformat()
                       if 'reg_complete' in times else '',
               ue_pdu_request_utc=a.astimezone(timezone.utc).isoformat(),
               ue_pdu_success_utc=b.astimezone(timezone.utc).isoformat(),tsn=tsn,
               data_utc=text_utc(start),sack_utc=text_utc(end),data_to_sack_ms=gap,
               bukti='overlap temporal; NGAP tidak di-assign ke IMSI oleh parser'))
    return candidates

def analyze(root):
    rng=random.Random(SEED)
    raw=read(root/'per_ue_baru.csv')
    runs=defaultdict(list)
    for row in raw:
        runs[row['run_id']].append(row)
    packet_rows=[]
    spike_rows=[]
    run_rows=[]
    resource_rows=[]
    pergroup=defaultdict(list)
    destinations=[]
    for rid, rows in runs.items():
        r=rows[0]
        good=[z for z in rows if z['sukses']=='1']
        arm=r['kampanye']
        group=r['kondisi'] if arm=='E1' else r['blok']
        vals={k:[float(z[k]) for z in good] for k in ['reg_ms','pdu_ms','total_ms']}
        pcap=root/'runs'/rid/'ngap.pcap'
        packet_gap=[]
        if pcap.exists():
            socket_file=root/f"{arm}_{r['blok']}_socket.json"
            details=json.loads(socket_file.read_text())
            packets=packet_gaps(pcap,details)
            spike_rows.extend(overlap_candidates(rows,pcap.parent,packets))
            for tsn, when, sent, cum, gap in packets:
                packet_rows.append(dict(kampanye=arm,blok=r['blok'],run_id=rid,timer_ms=r['timer_ms'],
                                        tsn=tsn,data_utc=text_utc(when),sack_utc=text_utc(sent),cum_ack=cum,data_to_sack_ms=gap))
                packet_gap.append(gap)
        run=dict(kampanye=arm,kondisi=r['kondisi'],n_ue=r['n_ue'],run_id=rid,blok=r['blok'],
                 timer_ms=r['timer_ms'],ue_sukses=len(good),ue_target=len(rows),
                 reg_median_ms=median(vals['reg_ms']) if good else '',
                 pdu_median_ms=median(vals['pdu_ms']) if good else '',
                 pdu_p95_ue_ms=nearest(vals['pdu_ms']) if good else '',
                 total_median_ms=median(vals['total_ms']) if good else '',
                 pdu_ge_200=sum(x>=200 for x in vals['pdu_ms']),
                 jumlah_data_sack=len(packet_gap),data_sack_p95_ms=nearest(packet_gap) if packet_gap else '',
                 data_sack_ge190=sum(x>=190 for x in packet_gap))
        run_rows.append(run)
        uelog=root/'runs'/rid/'ue.log'
        if uelog.exists():
            lines=uelog.read_text(errors='replace')
            ip=re.search(r'GNB_IP: (\S+)',lines)
            destinations.append(dict(kampanye=arm,blok=r['blok'],run_id=rid,
                kondisi=r['kondisi'],ip_gnb_dipilih=ip[1] if ip else '',
                ue_sukses=len(good),ue_target=len(rows),
                gagal_cell_selection=int('Cell selection failure' in lines)))
        resource=root/'runs'/rid/'resource.txt'
        groups=defaultdict(dict)
        if resource.exists():
            for line in resource.read_text().splitlines():
                parts=line.split()
                if len(parts)!=4: continue
                pod,container,cpu,memory=parts
                nf=next((n for n in ('amf','ausf','bsf','nrf','nssf','pcf','scp','smf','udm','udr')
                         if pod.startswith(f'open5gs-{n}-')),None)
                if nf is None or container not in (f'open5gs-{nf}','istio-proxy'): continue
                cpu_number=re.fullmatch(r'([0-9.]+)(n|u|m)?',cpu)
                mem_number=re.fullmatch(r'([0-9.]+)(Ki|Mi|Gi)?',memory)
                if not cpu_number or not mem_number: continue
                cv,cu=cpu_number.groups()
                mv,mu=mem_number.groups()
                cpu_mcpu=float(cv)*{None:1000,'n':.000001,'u':.001,'m':1}[cu]
                mem_mib=float(mv)*{None:1/1048576,'Ki':1/1024,'Mi':1,'Gi':1024}[mu]
                tag='envoy' if container=='istio-proxy' else 'aplikasi_NF'
                groups[tag][nf]=(cpu_mcpu,mem_mib)
        for tag, vals in groups.items():
            resource_rows.append(dict(kampanye=arm,kondisi=r['kondisi'],blok=r['blok'],run_id=rid,
                komponen=tag,jumlah_nf=len(vals),cpu_mcpu=round(sum(x[0] for x in vals.values()),3),
                mem_mib=round(sum(x[1] for x in vals.values()),3)))
        pergroup[arm,group].append(run)
    write_rows(root,'per_run_baru.csv',run_rows)
    good_addresses=defaultdict(Counter)
    for r in destinations:
        if r['ue_sukses']==r['ue_target'] and r['ip_gnb_dipilih']:
            good_addresses[r['kampanye'],r['blok']][r['ip_gnb_dipilih']]+=1
    for r in destinations:
        observed=good_addresses[r['kampanye'],r['blok']]
        r['ip_modal_run_sukses']=observed.most_common(1)[0][0] if observed else ''
    write_rows(root,'gnb_ip_per_run.csv',destinations,
        ['kampanye','blok','run_id','kondisi','ip_gnb_dipilih','ue_sukses','ue_target',
         'gagal_cell_selection','ip_modal_run_sukses'])
    write_rows(root,'resource_per_run.csv',resource_rows,
               ['kampanye','kondisi','blok','run_id','komponen','jumlah_nf','cpu_mcpu','mem_mib'])
    blocks=defaultdict(list)
    for r in run_rows: blocks[r['kampanye'],r['blok']].append(r)
    write_rows(root,'ringkasan_per_blok.csv',[
        dict(kampanye=arm,blok=block,kondisi=rr[0]['kondisi'],jumlah_run=len(rr),
             ue_sukses=sum(r['ue_sukses'] for r in rr),ue_target=sum(r['ue_target'] for r in rr),
             median_total_ms=median(vals) if vals else '',
             jumlah_spike=sum(r['pdu_ge_200'] for r in rr))
        for (arm,block),rr in blocks.items()
        for vals in [[r['total_median_ms'] for r in rr if r['total_median_ms']!='']]])
    write_rows(root,'data_sack_per_packet.csv',packet_rows,
               ['kampanye','blok','run_id','timer_ms','tsn','data_utc','sack_utc','cum_ack','data_to_sack_ms'])
    write_rows(root,'spike_timeline_baru.csv',spike_rows,
               ['kampanye','blok','run_id','ue_id','pdu_ms','ue_reg_complete_utc','ue_pdu_request_utc',
                'ue_pdu_success_utc','tsn','data_utc','sack_utc','data_to_sack_ms','bukti'])
    per_ue_candidates=defaultdict(list)
    candidate_ues=defaultdict(set)
    for z in spike_rows:
        per_ue_candidates[z['run_id'],z['ue_id']].append(z)
        candidate_ues[z['run_id'],z['tsn']].add(z['ue_id'])
    derived=[]
    for r in raw:
        copy=r.copy()
        matches=per_ue_candidates[r['run_id'],r['ue_id']]
        if len(matches)==1 and len(candidate_ues[r['run_id'],matches[0]['tsn']])==1:
            copy['sack_ms']=matches[0]['data_to_sack_ms']
        derived.append(copy)
    write_rows(root,'per_ue_dengan_korelasi.csv',derived)
    summary=[]
    draws={}
    for (arm,group), rr in pergroup.items():
        ls=[r['total_median_ms'] for r in rr if r['total_median_ms']!='']
        r1=rr[0]
        boots=[median(rng.choices(ls,k=len(ls))) for _ in range(B)] if ls else []
        lo,hi=ci(boots) if boots else ('','')
        if boots: draws[arm,group]=(median(ls),boots)
        pdu=[r['pdu_p95_ue_ms'] for r in rr if r['pdu_p95_ue_ms']!='']
        gaps=[p['data_to_sack_ms'] for p in packet_rows if p['kampanye']==arm and p['blok']==group]
        summary.append(dict(kampanye=arm,platform='on-premises',kondisi=r1['kondisi'],n_ue=r1['n_ue'],
                            jumlah_run=len(rr),median_ms=median(ls) if ls else '',p95_ms=nearest(ls) if ls else '',
                            sd_ms=round(stdev(ls),3) if len(ls)>1 else '',ci95_bawah=lo,ci95_atas=hi,
                            selisih_ms_vs_baseline='',overhead_persen='',blok=group,timer_ms=r1['timer_ms'],
                            run_valid=len(ls),ue_sukses=sum(r['ue_sukses'] for r in rr),
                            ue_target=sum(r['ue_target'] for r in rr),
                            median_p95_pdu_ms=median(pdu) if pdu else '',
                            pdu_ge_200=sum(r['pdu_ge_200'] for r in rr),
                            jumlah_data_sack=len(gaps),data_sack_p95_ms=nearest(gaps) if gaps else ''))
    contrasts=[]
    for arm, test, control in [('E1','sidecar_plaintext','baseline_no_mtls'),
                               ('E1','sbi_mtls_permissive','sidecar_plaintext'),
                               ('E1','sbi_mtls_permissive','baseline_no_mtls'),
                               ('E2','B','A'),('E2','A2','A'),('E3','B','A'),('E3','A2','A')]:
        if (arm,test) not in draws or (arm,control) not in draws: continue
        med,sample=draws[arm,test]
        base_med,base_samples=draws[arm,control]
        lo,hi=ci(a-b for a,b in zip(sample,base_samples))
        ol,oh=ci(100*(a/b-1) for a,b in zip(sample,base_samples))
        contrasts.append(dict(kampanye=arm,perlakuan=test,pembanding=control,selisih_ms=med-base_med,
                              ci95_selisih_bawah=lo,ci95_selisih_atas=hi,overhead_persen=round(100*(med/base_med-1),4),
                              ci95_overhead_bawah=ol,ci95_overhead_atas=oh))
        if control in ('baseline_no_mtls','A'):
            row=next(r for r in summary if r['kampanye']==arm and r['blok']==test)
            row['selisih_ms_vs_baseline']=med-base_med
            row['overhead_persen']=round(100*(med/base_med-1),4)
    write_rows(root,'ringkasan_baru.csv',summary)
    write_rows(root,'kontras_baru.csv',contrasts,
               ['kampanye','perlakuan','pembanding','selisih_ms','ci95_selisih_bawah',
                'ci95_selisih_atas','overhead_persen','ci95_overhead_bawah','ci95_overhead_atas'])
    return summary, contrasts

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    args=parser.parse_args()
    summary,contrasts=analyze(args.folder)
    print(json.dumps(dict(summary=summary,contrasts=contrasts),indent=2))
