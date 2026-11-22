"""Audit arsip skripsi secara lokal. Tidak memanggil kubectl atau Azure."""
import csv
import hashlib
import json
import math
import random
import re
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, median, stdev

OUT = Path(__file__).resolve().parent
ROOT = OUT.parent
RES = ROOT / 'results'
B = 10_000
SEED = 20261122
BASE = 'baseline_no_mtls'
MESH = 'sbi_mtls_permissive'
EARLY = [
    ('on-premises', BASE, 'attach_latency-tahap1.csv', 30),
    ('on-premises', MESH, 'attach_latency.csv', 30),
    ('AKS', BASE, 'attach_latency_aks_no-zt.csv', 10),
    ('AKS', MESH, 'attach_latency_aks_mtls.csv', 10),
]
SACK = RES / 'causal_trace_sctp_socket_delay_20261020'
SACK_INPUTS = [
    ('A_200ms_initial', RES / 'causal_trace_amf_syscall_filtered_20261020'),
    ('B_20ms', SACK / 'campaign_8ue_mtls_20ms_retry01'),
    ('A2_200ms_reversal', SACK / 'campaign_8ue_mtls_200ms_reversal'),
]
SWEEP = [('load_sweep_raw_20260922-130816.csv', (1, 2, 4, 8, 16)),
         ('load_sweep_raw_20260923-141752.csv', (32,))]
KEY = ['kampanye', 'platform', 'kondisi', 'n_ue']
UE_FIELDS = KEY + ['run_id', 'ue_id', 'reg_ms', 'pdu_ms', 'total_ms', 'sukses', 'sack_ms']
SUMMARY_FIELDS = KEY + ['jumlah_run', 'median_ms', 'p95_ms', 'sd_ms',
                         'ci95_bawah', 'ci95_atas', 'selisih_ms_vs_baseline', 'overhead_persen',
                         'ci95_selisih_bawah_ms', 'ci95_selisih_atas_ms',
                         'ci95_overhead_bawah_persen', 'ci95_overhead_atas_persen']
NFS = {'amf', 'ausf', 'bsf', 'nrf', 'nssf', 'pcf', 'scp', 'smf', 'udm', 'udr'}

def read(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))

def write(name, rows, fields=None):
    with (OUT / 'data' / name).open('w', newline='') as f:
        w = csv.DictWriter(f, fields or list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def q(xs, p):
    rank = (len(xs) - 1) * p
    lo, hi = math.floor(rank), math.ceil(rank)
    return xs[lo] + (xs[hi] - xs[lo]) * (rank - lo)

def ci(draws):
    xs = sorted(draws)
    return tuple(round(q(xs, p), 4) for p in (.025, .975))

def nearest(xs, p=.95):
    return sorted(xs)[math.ceil(len(xs) * p) - 1]

def num(s):
    return float(s) if s != '' else ''

def load():
    rows, manifest = [], []
    def register(path, records):
        manifest.append(dict(sumber=str(path.relative_to(ROOT)), baris=len(records),
                             sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    for platform, condition, name, runs in EARLY:
        path = RES / name
        records = read(path)
        register(path, records)
        assert Counter(int(r['iteration']) for r in records) == {i: 2 for i in range(1, runs+1)}
        for r in records:
            reg, pdu, total = [num(r[k]) for k in ('reg_latency_ms', 'pdu_latency_ms', 'total_latency_ms')]
            rows.append(dict(zip(UE_FIELDS, ('sesi_awal',platform,condition,2,int(r['iteration']),
                                             r['imsi'],reg,pdu,total,int(all(isinstance(x,float) for x in (reg,pdu,total))),''))))
    spike_matches = {(r['arm'], int(r['run']), r['imsi']): r['data_to_sack_ms']
                     for r in read(SACK/'spike_pdu_sack_timeline.csv')}
    secondary = [('load_sweep', name, RES/name, loads, 20) for name, loads in SWEEP]
    secondary += [('sack_8ue', arm, folder/'attach_events.csv', (8,), 10) for arm,folder in SACK_INPUTS]
    for campaign, label, path, loads, n_runs in secondary:
        records = read(path)
        register(path, records)
        counts = Counter()
        for r in records:
            n, run = int(r['concurrent_ues']), int(r['run'])
            condition = r['condition'] if campaign == 'load_sweep' else label
            counts[condition,n,run] += 1
            rows.append(dict(zip(UE_FIELDS, (campaign,'on-premises',condition,n,run,r['imsi'],
                num(r['registration_latency_ms']),num(r['pdu_latency_ms']),num(r['total_attach_latency_ms']),
                int(r['success']),spike_matches.get((condition,run,r['imsi']),'')))))
        conditions = [BASE,MESH] if campaign == 'load_sweep' else [label]
        assert counts == {(c,n,i):n for c in conditions for n in loads for i in range(1,n_runs+1)}, path
    keys = [tuple(r[k] for k in KEY+['run_id','ue_id']) for r in rows]
    assert len(keys) == len(set(keys))
    write('sumber_data.csv', manifest)
    return rows

def summarize(rows):
    by_run, by_cell = defaultdict(list), defaultdict(list)
    for r in rows:
        by_run[tuple(r[k] for k in KEY+['run_id'])].append(r)
    run_rows = []
    for k, rr in sorted(by_run.items()):
        ok = [u for u in rr if u['sukses'] and isinstance(u['total_ms'],float)]
        if not ok:
            continue
        med = {f'median_{m}':median(u[m] for u in ok) for m in ('reg_ms','pdu_ms','total_ms')}
        run_rows.append(dict(zip(KEY+['run_id'],k), target_ue=len(rr), ue_sukses=len(ok), **med))
        by_cell[k[:-1]].append(med['median_total_ms'])
    write('per_run.csv',run_rows)
    rng = random.Random(SEED)
    samples = {k:[median(rng.choices(xs,k=len(xs))) for _ in range(B)] for k,xs in by_cell.items()}
    summary = []
    for k, xs in by_cell.items():
        campaign, platform, condition, n = k
        low,high = ci(samples[k])
        stats = dict(jumlah_run=len(xs),median_ms=median(xs),p95_ms=nearest(xs),
                     sd_ms=round(stdev(xs),4),ci95_bawah=low,ci95_atas=high)
        bk = (campaign,platform,BASE,n)
        if condition == BASE:
            stats.update(selisih_ms_vs_baseline=0, overhead_persen=0)
        if condition != BASE and bk in by_cell:
            mb, mm = median(by_cell[bk]),median(xs)
            pair = list(zip(samples[k],samples[bk]))
            dl,dh = ci(a-b for a,b in pair)
            ol,oh = ci(100*(a/b-1) for a,b in pair)
            stats.update(selisih_ms_vs_baseline=round(mm-mb,4),overhead_persen=round(100*(mm/mb-1),4),
                         ci95_selisih_bawah_ms=dl,ci95_selisih_atas_ms=dh,
                         ci95_overhead_bawah_persen=ol,ci95_overhead_atas_persen=oh)
        summary.append(dict(zip(KEY,k),**stats))
    write('ringkasan.csv',summary,SUMMARY_FIELDS)
    one = [r for r in rows if r['kampanye']=='load_sweep' and r['n_ue']==1]
    write('load_sweep_1ue.csv',one,UE_FIELDS)
    write('load_sweep_1ue_fase.csv',[
        dict(kondisi=c, metrik=m, jumlah_ue=len(xs), median_ms=median(xs), minimum_ms=min(xs),
             maksimum_ms=max(xs), jumlah_ge_200ms=sum(x>=200 for x in xs))
        for c in (BASE,MESH) for m in ('reg_ms','pdu_ms','total_ms')
        for xs in [[r[m] for r in one if r['kondisi']==c and r['sukses']]]])

def resource_audit():
    output=[]
    for p in sorted(RES.glob('resource_usage*.json')):
        data=json.loads(p.read_text())
        for kind, w in [('cpu',1000),('mem',1/1024**2)]:
            samples=defaultdict(float)
            for row in data[kind]:
                m=row['metric']
                pod=m.get('pod','')
                if not pod.startswith('open5gs-'):
                    continue
                nf=pod.split('-')[1]
                if nf in NFS or nf=='upf':
                    samples[(nf,m.get('container',''))] += float(row['value'][1])*w
            for (nf,container),v in sorted(samples.items()):
                output.append(dict(sumber=p.name,window_s=data['end']-data['start'],nf=nf,
                                   container=container,metrik=kind,nilai=round(v,8)))
    write('resource_seri_terpilih.csv',output)

def log_audit():
    patterns = {
        'HTTP_400':re.compile(r'HTTP response error\s*\[400\]|"HTTP/\S+"\s+400\b|HTTP/\S+"\s+400\b',re.I),
        'HTTP_403':re.compile(r'HTTP response error\s*\[403\]|"HTTP/\S+"\s+403\b|HTTP/\S+"\s+403\b',re.I),
        'PAYLOAD_NOT_FORWARDED':re.compile(r'PAYLOAD_NOT_FORWARDED'),
        'upstream_reset_before_response_started':re.compile(r'upstream_reset_before_response_started'),
    }
    counts = []
    unique = defaultdict(set)
    examples = defaultdict(list)
    eligible=0
    read_errors=[]
    hashes=set()
    counters=[]
    for p in sorted([*RES.rglob('*'),*(ROOT/'logs').rglob('*')]):
        if not p.is_file() or p.suffix not in ('.log','.txt','.prom','.stats','.json','.yaml'):
            continue
        if p.stat().st_size > 15*1024**2:
            read_errors.append(f'{p.relative_to(ROOT)}: >15 MiB')
            continue
        try:
            content=p.read_bytes()
            eligible+=1
        except OSError as exc:
            read_errors.append(f'{p.relative_to(ROOT)}: {exc.strerror}')
            continue
        if re.search(rb'(?:upstream_cx_total|upstream_rq_total)',content):
            counters.append(str(p.relative_to(ROOT)))
        if p.suffix not in ('.log','.txt'):
            continue
        fingerprint=hashlib.sha256(content).digest()
        if fingerprint in hashes:
            continue
        hashes.add(fingerprint)
        if ('trace' in p.name and 'perf' in p.name) or p.name.endswith('_perf_script.txt'):
            continue
        local=Counter()
        for n, line in enumerate(content.decode(errors='replace').splitlines(),1):
            for key,pattern in patterns.items():
                if pattern.search(line):
                    local[key]+=1
                    if line not in unique[key] and len(examples[key])<3:
                        clean=re.sub(r'\b99970\d{10}\b','IMSI-lab-redacted',line)
                        examples[key].append(f'{p.relative_to(ROOT)}:{n}: {clean[:500]}')
                    unique[key].add(line)
        for key,count in local.items():
            counts.append(dict(berkas=str(p.relative_to(ROOT)),kategori=key,baris=count))
    write('discovery_error_per_file.csv',counts,['berkas','kategori','baris'])
    totals=Counter()
    for row in counts:
        totals[row['kategori']]+=row['baris']
    report=dict(berkas_dibaca=eligible,berkas_log_txt_hash_unik=len(hashes),
                baris={key:totals[key] for key in patterns},
                baris_teks_unik={key:len(unique[key]) for key in patterns},
                path_kandidat_counter=counters,tidak_dibaca=read_errors)
    (OUT/'data'/'lingkup_audit_log.json').write_text(json.dumps(report,indent=2)+'\n')
    (OUT/'log_contoh'/'discovery_error.txt').write_text('\n\n'.join(
        key+'\n'+'\n'.join(rows) for key,rows in examples.items())+'\n')
    return report

if __name__ == '__main__':
    rows=load()
    write('per_ue.csv',rows,UE_FIELDS)
    summarize(rows)
    resource_audit()
    log=log_audit()
    print(f'{len(rows)} catatan UE; {B} bootstrap; seed {SEED}')
    print(json.dumps(log,indent=2)[:2800])
