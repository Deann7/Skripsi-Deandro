#!/usr/bin/env python3
"""Summarize saved host samples; no live host or cluster changes."""
import argparse,csv,statistics
from pathlib import Path
from analyze_variance_mitigation import read,write,time_of,PHASES,CONDITIONS
p=argparse.ArgumentParser(); p.add_argument('study',type=Path); args=p.parse_args()
out=args.study
rows=[]
for phase in PHASES:
    runs=read(out/phase/'runs.csv')
    for condition in CONDITIONS:
        samples=read(out/phase/(condition+'_host_timeseries.csv'))
        for run in (r for r in runs if r['condition']==condition):
            window=[s for s in samples if time_of(run['started_at_utc'])<=time_of(s['sampled_at_utc'])<=time_of(run['pod_cpu_ram_snapshot_at_utc'])]
            duration=(time_of(window[-1]['sampled_at_utc'])-time_of(window[0]['sampled_at_utc'])).total_seconds()
            rows.append({'phase':phase,'condition':condition,'run':run['run'],'n_samples':len(window),
                         'mean_cpu_busy_pct':statistics.mean(float(s['cpu_busy_pct']) for s in window if s['cpu_busy_pct']),
                         'peak_cpu_busy_pct':max(float(s['cpu_busy_pct']) for s in window if s['cpu_busy_pct']),
                         'mean_frequency_mhz':statistics.mean(float(s['mean_frequency_khz'])/1000 for s in window),
                         'peak_cpu_psi_some_avg10':max(float(s['cpu_psi_some_avg10']) for s in window),
                         'mean_available_memory_mib':statistics.mean(float(s['mem_available_kib'])/1024 for s in window),
                         'irq_rate_per_second':(int(window[-1]['irq_count'])-int(window[0]['irq_count']))/duration,
                         'softirq_rate_per_second':(int(window[-1]['softirq_count'])-int(window[0]['softirq_count']))/duration,
                         'context_switches_per_second':(int(window[-1]['context_switches'])-int(window[0]['context_switches']))/duration})
path=out/'host_by_run.csv'
if path.exists(): raise SystemExit('Refusing to overwrite existing host summary')
write(path,rows)
for phase in PHASES:
 for condition in CONDITIONS:
  group=[r for r in rows if r['phase']==phase and r['condition']==condition]
  print(phase,condition,'frequency median run mean MHz',round(statistics.median(r['mean_frequency_mhz'] for r in group),1),
        'CPU median run mean %',round(statistics.median(r['mean_cpu_busy_pct'] for r in group),1))
