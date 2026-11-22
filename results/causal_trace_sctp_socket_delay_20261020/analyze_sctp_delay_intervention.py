#!/usr/bin/env python3
"""Compare run-level attach latency and SCTP DATA-to-SACK timing across A-B-A."""
import csv, datetime, json, math, random, re, statistics, subprocess
from pathlib import Path
BASE=Path('/home/dean/skripsi/results')
OUT=BASE/'causal_trace_sctp_socket_delay_20261020'
ARMS=[
 ('A_200ms_initial',200,BASE/'causal_trace_amf_syscall_filtered_20261020'),
 ('B_20ms_intervention',20,OUT/'campaign_8ue_mtls_20ms_retry01'),
 ('A2_200ms_reversal',200,OUT/'campaign_8ue_mtls_200ms_reversal'),
]
def pct(xs,p):
 z=sorted(xs)
 return z[min(len(z)-1,max(0,math.ceil(p*len(z))-1))] if z else None
def parse_pcap(root,row,arm,timer):
 rid=row['run_id']; pcap=root/'runs'/rid/f'{rid}.pcap'
 proc=subprocess.run(['tcpdump','-tt','-nn','-r',str(pcap),'sctp port 38412'],text=True,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=True)
 data=[];sacks=[]
 for line in proc.stdout.splitlines():
  m=re.match(r'^(\d+\.\d+)\s+\S+\s+(?:P|Out)\s+IP\s+(\S+)\s+>\s+(\S+):\s+sctp.*$',line)
  if not m:continue
  ts,src,dst=float(m.group(1)),m.group(2),m.group(3)
  if src.startswith('10.42.0.92.57203') and dst.startswith('10.42.0.235.38412'):
   data.extend((ts,int(x.group(1))) for x in re.finditer(r'\[DATA\].*?\[TSN: (\d+)\]',line))
  if src.startswith('10.42.0.235.38412') and dst.startswith('10.42.0.92.57203'):
   sacks.extend((ts,int(x.group(1))) for x in re.finditer(r'\[SACK\] \[cum ack (\d+)\]',line))
 out=[]
 for ts,tsn in data:
  candidates=[(st-ts,st,ack) for st,ack in sacks if st>=ts and ack>=tsn]
  if not candidates:continue
  delay,st,ack=min(candidates)
  out.append({'arm':arm,'timer_ms':timer,'run_id':rid,'data_epoch':ts,'tsn':tsn,'sack_epoch':st,'cum_ack':ack,'data_to_sack_ms':delay*1000})
 return out
def summarize_runs(root,arm,timer):
 rows=list(csv.DictReader((root/'attach_events.csv').open()))
 grouped={}
 for r in rows:grouped.setdefault(r['run_id'],[]).append(r)
 runs=[];packets=[]
 for rid,rs in sorted(grouped.items()):
  reg=[float(r['registration_latency_ms']) for r in rs];pdu=[float(r['pdu_latency_ms']) for r in rs];total=[float(r['total_attach_latency_ms']) for r in rs]
  runs.append({'arm':arm,'timer_ms':timer,'run_id':rid,'run':int(rs[0]['run']),'ues':len(rs),'successes':sum(int(r['success']) for r in rs),'success_rate_pct':100*sum(int(r['success']) for r in rs)/len(rs),
   'registration_median_ms':statistics.median(reg),'registration_p95_ms':pct(reg,.95),'registration_sd_ms':statistics.stdev(reg),
   'pdu_median_ms':statistics.median(pdu),'pdu_p95_ms':pct(pdu,.95),'pdu_sd_ms':statistics.stdev(pdu),
   'total_median_ms':statistics.median(total),'total_p95_ms':pct(total,.95),'total_sd_ms':statistics.stdev(total),
   'pdu_ge_200ms':sum(x>=200 for x in pdu),'pdu_max_ms':max(pdu)})
  packets.extend(parse_pcap(root,rs[0],arm,timer))
 return runs,packets,rows
def boot_ci(values,seed):
 rng=random.Random(seed);bs=[]
 for _ in range(20000):bs.append(statistics.median(rng.choice(values) for _ in values))
 return [pct(bs,.025),pct(bs,.975)]
allruns=[];allpackets=[];summary={}
for arm,timer,root in ARMS:
 runs,packets,raw=summarize_runs(root,arm,timer);allruns+=runs;allpackets+=packets
 per={}
 for metric in ('registration_median_ms','registration_p95_ms','pdu_median_ms','pdu_p95_ms','total_median_ms','total_p95_ms'):
  vals=[float(r[metric]) for r in runs]
  per[metric]={'median_of_run_values':statistics.median(vals),'mean_of_run_values':statistics.mean(vals),'sd_across_runs':statistics.stdev(vals),
               'min':min(vals),'max':max(vals),'bootstrap_95ci_median_run_value':boot_ci(vals,20261020+timer+len(metric)+len(arm))}
 ue_reg=[float(r['registration_latency_ms']) for r in raw];ue_pdu=[float(r['pdu_latency_ms']) for r in raw];ue_total=[float(r['total_attach_latency_ms']) for r in raw]
 gaps=[p['data_to_sack_ms'] for p in packets]
 long= [p for p in packets if p['data_to_sack_ms']>=190]
 long_sacks={(p['run_id'],round(p['sack_epoch'],6)) for p in long}
 per.update({'runs':len(runs),'successful_ues':sum(int(r['success']) for r in raw),'total_ues':len(raw),
  'pdu_ge_200ms_ue_count':sum(x>=200 for x in ue_pdu),'pdu_ge_200ms_run_count':sum(1 for r in runs if r['pdu_ge_200ms']),
  'registration_ue_median_ms':statistics.median(ue_reg),'registration_ue_p95_ms':pct(ue_reg,.95),'registration_ue_sd_ms':statistics.stdev(ue_reg),
  'pdu_ue_median_ms':statistics.median(ue_pdu),'pdu_ue_p95_ms':pct(ue_pdu,.95),'pdu_ue_sd_ms':statistics.stdev(ue_pdu),'pdu_ue_max_ms':max(ue_pdu),
  'total_ue_median_ms':statistics.median(ue_total),'total_ue_p95_ms':pct(ue_total,.95),'total_ue_sd_ms':statistics.stdev(ue_total),
  'sctp_data_sack_samples':len(gaps),'sctp_data_sack_median_ms':statistics.median(gaps),'sctp_data_sack_p95_ms':pct(gaps,.95),'sctp_data_sack_max_ms':max(gaps),
  'sctp_data_sack_ge_100ms':sum(x>=100 for x in gaps),'sctp_data_sack_ge_150ms':sum(x>=150 for x in gaps),'sctp_data_sack_ge_190ms_chunks':len(long),
  'sctp_data_sack_ge_190ms_distinct_ack_packets':len(long_sacks)})
 summary[arm]=per
with (OUT/'run_level_latency_comparison.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(allruns[0]));w.writeheader();w.writerows(allruns)
with (OUT/'sctp_data_sack_by_packet.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(allpackets[0]));w.writeheader();w.writerows(allpackets)
with (OUT/'sctp_data_sack_by_run.csv').open('w',newline='') as f:
 fields=['arm','timer_ms','run_id','samples','median_ms','p95_ms','max_ms','ge100ms','ge150ms','ge190ms','distinct_ge190ms_sack_packets']
 w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
 for arm,timer,root in ARMS:
  ids=sorted({p['run_id'] for p in allpackets if p['arm']==arm})
  for rid in ids:
   ps=[p for p in allpackets if p['arm']==arm and p['run_id']==rid];vals=[p['data_to_sack_ms'] for p in ps]
   long={(round(p['sack_epoch'],6)) for p in ps if p['data_to_sack_ms']>=190}
   w.writerow({'arm':arm,'timer_ms':timer,'run_id':rid,'samples':len(vals),'median_ms':statistics.median(vals),'p95_ms':pct(vals,.95),'max_ms':max(vals),
    'ge100ms':sum(x>=100 for x in vals),'ge150ms':sum(x>=150 for x in vals),'ge190ms':sum(x>=190 for x in vals),'distinct_ge190ms_sack_packets':len(long)})
(OUT/'intervention_analysis.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))
