#!/usr/bin/env python3
"""Describe the controlled mitigation pilot at run level, without causal claims."""
import argparse,csv,json,math,re,shlex,statistics
from collections import defaultdict
from datetime import datetime,timezone
from pathlib import Path
import run_onprem_load_sweep as base

PHASES=('01_original','02_services_paused','03_services_paused_performance')
NAMES={'01_original':'Awal','02_services_paused':'Service dihentikan','03_services_paused_performance':'Service + CPU performance'}
CONDITIONS=('baseline_no_mtls','sbi_mtls_permissive')
METRICS=('registration_latency_ms','pdu_latency_ms','total_attach_latency_ms')


def read(path):
    with path.open(newline='') as f: return list(csv.DictReader(f))


def write(path,rows,fields=None):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields or list(rows[0])); w.writeheader(); w.writerows(rows)


def nearest(values,p=.95): return sorted(values)[max(0,math.ceil(len(values)*p)-1)]


def change(new,old): return round(100*(new-old)/old,3) if old else ''


def time_of(s):
    # Python 3.10 requires at most microseconds; CRI prefixes can have 9 digits.
    return datetime.fromisoformat(re.sub(r'(\.\d{6})\d+',r'\1',s.replace('Z','+00:00')))


def category(row):
    name=row['container']
    if name=='istio-proxy': return 'istio_proxy'
    if name in base.NF_DEPLOYMENTS: return 'open5gs_nf_app'
    if name=='mongodb': return 'mongodb'
    if name=='open5gs-upf': return 'upf'
    if name=='ues': return 'ueransim_ue'
    if name=='gnodeb': return 'ueransim_gnb'
    return 'other'


def cri_cpu_mean(samples):
    ordered=sorted(samples,key=lambda r:int(r['cri_cpu_timestamp_ns']))
    elapsed=cpu=intervals=0
    for before,after in zip(ordered,ordered[1:]):
        dt=int(after['cri_cpu_timestamp_ns'])-int(before['cri_cpu_timestamp_ns'])
        dc=int(float(after['cpu_core_nanoseconds']))-int(float(before['cpu_core_nanoseconds']))
        if dt>0 and dc>=0:
            elapsed+=dt; cpu+=dc; intervals+=1
    if not elapsed:
        raise ValueError('Insufficient fresh CRI CPU counter intervals; do not substitute zero')
    return 1000*cpu/elapsed,intervals


def mutual_tls_socket(socket):
    if socket.get('name')!='envoy.transport_sockets.tls': return False
    context=socket.get('typed_config',{}).get('common_tls_context',{})
    return bool(context.get('tls_certificate_sds_secret_configs') and
                context.get('combined_validation_context',{}).get('validation_context_sds_secret_config'))


def tls_maps(data):
    policies={}
    endpoints={}
    for cluster in data.get('clusters',[]):
        socket=cluster.get('transport_socket',{})
        unconditional=mutual_tls_socket(socket)
        matches=[m.get('match',{}).get('tlsMode') for m in cluster.get('transport_socket_matches',[]) if mutual_tls_socket(m.get('transport_socket',{}))]
        policies[cluster['name']]=(unconditional,'istio' in matches)
    for assignment in data.get('endpoints',[]):
        cluster=assignment['cluster_name']
        for locality in assignment.get('endpoints',[]):
            for item in locality.get('lb_endpoints',[]):
                addr=item.get('endpoint',{}).get('address',{}).get('socket_address',{})
                host=f"{addr.get('address')}:{addr.get('port_value')}"
                metadata=item.get('metadata',{}).get('filter_metadata',{})
                mode=next((value.get('tlsMode') for value in metadata.values() if isinstance(value,dict) and value.get('tlsMode')),None)
                endpoints[(cluster,host)]=mode
    return policies,endpoints


def coverage(out,phase):
    entries=[]
    for path in (out/phase/'envoy').glob('*.log'):
        nf=path.stem; transport=path.with_name(nf+'_sbi_transport.json')
        policies,endpoints=tls_maps(json.loads(transport.read_text())) if transport.exists() else ({},{})
        supplement=out/'artifacts'/(nf+'_final_sbi_transport.json')
        if not endpoints and supplement.exists():
            _,endpoints=tls_maps(json.loads(supplement.read_text()))
        for line in path.read_text().splitlines():
            if not line.startswith('['): continue
            try: tokens=shlex.split(line)
            except ValueError: continue
            if len(tokens)<19 or 'HTTP/' not in tokens[1]: continue
            cluster=tokens[16]; host=tokens[15]
            if not (cluster.startswith('outbound|7777|') or (cluster=='PassthroughCluster' and host.endswith(':7777'))): continue
            success=tokens[3]=='-' and tokens[2].isdigit() and 100<=int(tokens[2])<600
            decision='failed_request' if not success else 'unknown'
            if success:
                if cluster=='PassthroughCluster': decision='plaintext_route'
                else:
                    unconditional,auto=policies.get(cluster,(False,False))
                    if unconditional or (auto and endpoints.get((cluster,host))=='istio'): decision='mtls_config_validated'
            entries.append({'phase':phase,'nf':nf,'timestamp':tokens[0].strip('[]'),'request':tokens[1],
                            'response_code':tokens[2],'response_flags':tokens[3],'upstream_host':host,
                            'upstream_cluster':cluster,'classification':decision})
    counts={key:sum(r['classification']==key for r in entries) for key in ('mtls_config_validated','plaintext_route','unknown','failed_request')}
    total=counts['mtls_config_validated']+counts['plaintext_route']+counts['unknown']
    return entries,{'phase':phase,'condition':'sbi_mtls_permissive',**counts,'responded_outbound_sbi_requests':total,
                    'mtls_config_validated_pct':round(100*counts['mtls_config_validated']/total,3) if total else ''}


def main():
    p=argparse.ArgumentParser(); p.add_argument('study',type=Path); p.add_argument('--runs',type=int,default=5)
    args=p.parse_args(); out=args.study
    report=out.parent.parent/'reports'/('variance_mitigation_'+out.name.removeprefix('variance_mitigation_')+'.md')
    if report.exists(): raise SystemExit('Existing report retained; refusing to rewrite this analysis')
    state=json.loads((out/'treatment_state.json').read_text())
    if state['status']!='completed' or state.get('restore_errors'): raise SystemExit('Campaign incomplete or rollback unresolved; refuse final success report')
    run_rows=[]; summaries=[]; raw_all=[]; resources=[]; all_diags=[]; spikes=[]; spike_windows=[]; cri_rows=[]; path_timings=[]; startup_timings=[]
    cri=read(out/'artifacts'/'ueransim_cri_timeseries.csv')
    for phase in PHASES:
        raw=read(out/phase/'ue_raw.csv'); diags=read(out/phase/'runs.csv'); raw_all.extend({'phase':phase,**r} for r in raw)
        all_diags.extend({'phase':phase,**r} for r in diags)
        samples=read(out/phase/'load_sweep_diagnostic_resource_timeseries.csv')
        for condition in CONDITIONS:
            selected=[r for r in diags if r['condition']==condition]
            if len(selected)!=args.runs or any(r['successful_ues']!='2' or r['new_pod_restart_count_after_attach']!='0' or r['new_pod_ready_after_attach']!='True' for r in selected):
                raise SystemExit(f'{phase}/{condition}: incomplete/failed repetitions')
            host=read(out/phase/(condition+'_host_timeseries.csv'))
            for diag in selected:
                run=diag['run']; rows=[r for r in raw if r['condition']==condition and r['run']==run]
                if len(rows)!=2 or any(r['success']!='1' for r in rows): raise SystemExit('Incomplete UE sample data')
                record={'phase':phase,'condition':condition,'run':int(run),'successful_ues':2,'expected_ues':2,
                        'started_at_utc':diag['started_at_utc'],'finished_at_utc':diag['finished_at_utc']}
                for metric in METRICS:
                    values=[float(r[metric]) for r in rows]
                    record[metric+'_run_median']=statistics.median(values)
                    record[metric+'_run_p95']=base.percentile(values,.95)
                run_rows.append(record)
                ue_text=(out/phase/diag['run_log_file']).read_text()
                normalized='\n'.join(line.split(' ',1)[1] if re.match(r'^\d{4}-\d\d-\d\dT',line) else line for line in ue_text.splitlines())
                parsed=base.parse_events(normalized,[r['imsi'] for r in rows])
                rrcs=[e['rrc'] for e in parsed.values()]
                spread=(max(rrcs)-min(rrcs)).total_seconds()*1000
                no_si=sum('no SI' in line and 'Suitable cell selection failed' in line for line in ue_text.splitlines())
                startup_timings.append({'phase':phase,'condition':condition,'run':int(run),'rrc_start_spread_ms':spread,'suitable_cell_no_si_warnings':no_si})
                amf_text=(out/phase/'load_sweep_diagnostic_core_logs'/condition/f'ue2_run{int(run):02d}'/'open5gs-amf.log').read_text()
                for row in rows:
                    imsi=row['imsi']
                    sends=[time_of(line.split(' ',1)[0]) for line in ue_text.splitlines() if f'[{imsi}|nas]' in line and 'Sending Registration Complete' in line]
                    receives=[time_of(line.split(' ',1)[0]) for line in amf_text.splitlines() if f'[imsi-{imsi}] Registration complete' in line]
                    successes=[time_of(line.split(' ',1)[0]) for line in ue_text.splitlines() if f'[{imsi}|nas]' in line and 'PDU Session establishment is successful' in line]
                    if not sends or not receives or not successes: raise SystemExit('Cannot correlate Registration Complete path')
                    path_timings.append({'phase':phase,'condition':condition,'run':int(run),'imsi':imsi,
                                         'ue_registration_complete_send_utc':sends[0].astimezone(timezone.utc).isoformat(),
                                         'amf_registration_complete_log_utc':receives[0].astimezone(timezone.utc).isoformat(),
                                         'send_to_amf_log_ms':round((receives[0]-sends[0]).total_seconds()*1000,3),
                                         'amf_complete_to_ue_pdu_success_ms':round((successes[0]-receives[0]).total_seconds()*1000,3),
                                         'registration_latency_ms':row['registration_latency_ms'],'pdu_latency_ms':row['pdu_latency_ms'],
                                         'rrc_start_spread_ms':spread,'same_ue_no_si_warning':any(f'[{imsi}|rrc]' in line and 'no SI' in line for line in ue_text.splitlines())})

                grouped=defaultdict(lambda:[0.,0.])
                for sample in samples:
                    if sample['condition']==condition and sample['run']==run and not sample['error']:
                        key=(sample['sampled_at_utc'],category(sample)); grouped[key][0]+=float(sample['cpu_millicores']); grouped[key][1]+=float(sample['memory_mib'])
                for cat in sorted({k[1] for k in grouped}):
                    values=[v for k,v in grouped.items() if k[1]==cat]
                    resources.append({'phase':phase,'condition':condition,'run':int(run),'category':cat,'n_samples':len(values),
                                      'mean_cpu_millicores':statistics.mean(v[0] for v in values),
                                      'mean_memory_mib':statistics.mean(v[1] for v in values)})
                matches=[r for r in cri if r['pod']==diag['new_ue_pod'] and r['cri_cpu_timestamp_ns'] and r['cpu_core_nanoseconds'] and r['working_set_mib'] and time_of(diag['started_at_utc'])<=time_of(r['sampled_at_utc'])<=time_of(diag['pod_cpu_ram_snapshot_at_utc'])]
                if not matches: raise SystemExit(f'Missing simulator CRI measurements: {phase}/{condition}/{run}')
                ue_cpu,n_cpu_intervals=cri_cpu_mean(matches)
                cri_rows.append({'phase':phase,'condition':condition,'run':int(run),'pod':diag['new_ue_pod'],'n_samples':len(matches),'resource_window_end_utc':diag['pod_cpu_ram_snapshot_at_utc'],
                                 'mean_cpu_millicores':ue_cpu,'n_cpu_counter_intervals':n_cpu_intervals,
                                 'mean_working_set_mib':statistics.mean(float(r['working_set_mib']) for r in matches),
                                 'source':'K3s CRI: 1000 * sum(delta CPU core ns) / sum(delta timestamp ns), collection through post-attach resource snapshot'})
                for row in rows:
                    if float(row['pdu_latency_ms'])<200: continue
                    spike={'phase':phase,**row}; spikes.append(spike)
                    text=(out/phase/row['run_log_file']).read_text()
                    normalized='\n'.join(line.split(' ',1)[1] if re.match(r'^\d{4}-\d\d-\d\dT',line) else line for line in text.splitlines())
                    events=base.parse_events(normalized,[r['imsi'] for r in rows])[row['imsi']]
                    start=events['pdu_request'].replace(tzinfo=timezone.utc); end=events['pdu_success'].replace(tzinfo=timezone.utc)
                    window=[r for r in host if start<=time_of(r['sampled_at_utc'])<=end]
                    spike_windows.append({'phase':phase,'condition':condition,'run':run,'imsi':row['imsi'],'pdu_ms':row['pdu_latency_ms'],
                                          'pdu_start_utc':start.isoformat(),'pdu_end_utc':end.isoformat(),'host_samples_in_pdu':len(window),
                                          'cpu_busy_peak_pct':max((float(r['cpu_busy_pct']) for r in window if r['cpu_busy_pct']),default=''),
                                          'cpu_psi_some_peak_avg10':max((float(r['cpu_psi_some_avg10']) for r in window),default='')})
            for metric in METRICS:
                values=[r[metric+'_run_median'] for r in run_rows if r['phase']==phase and r['condition']==condition]
                summaries.append({'phase':phase,'condition':condition,'metric':metric,'n_runs':len(values),
                                  'median_of_run_medians_ms':statistics.median(values),'p95_of_run_medians_ms':nearest(values),
                                  'sd_of_run_medians_ms':statistics.stdev(values),'attach_success_rate_pct':100.})
    lookup={(r['phase'],r['condition'],r['metric']):r for r in summaries}; effects=[]
    for condition in CONDITIONS:
        for phase, reference in [('02_services_paused','01_original'),('03_services_paused_performance','02_services_paused'),('03_services_paused_performance','01_original')]:
            for metric in METRICS:
                before=lookup[(reference,condition,metric)]; after=lookup[(phase,condition,metric)]
                effects.append({'condition':condition,'metric':metric,'reference_phase':reference,'treatment_phase':phase,
                                **{key+'_change_pct':change(after[key],before[key]) for key in ('median_of_run_medians_ms','p95_of_run_medians_ms','sd_of_run_medians_ms')}})
    overhead=[]
    for phase in PHASES:
        for metric in METRICS:
            b=lookup[(phase,CONDITIONS[0],metric)]; m=lookup[(phase,CONDITIONS[1],metric)]
            overhead.append({'phase':phase,'metric':metric,'median_overhead_pct':change(m['median_of_run_medians_ms'],b['median_of_run_medians_ms']),
                             'p95_overhead_pct':change(m['p95_of_run_medians_ms'],b['p95_of_run_medians_ms'])})
    coverage_rows=[]; coverage_entries=[]
    for phase in PHASES:
        entries,summary=coverage(out,phase); coverage_entries.extend(entries); coverage_rows.append(summary)
    write(out/'registration_complete_path.csv',path_timings); write(out/'startup_timing_by_run.csv',startup_timings)
    write(out/'run_level.csv',run_rows); write(out/'comparison.csv',summaries); write(out/'effects.csv',effects)
    write(out/'resource_by_run.csv',resources); write(out/'ue_cri_resource_by_run.csv',cri_rows); write(out/'overhead.csv',overhead)
    write(out/'spikes_pdu_ge200ms.csv',spikes, list(raw_all[0]))
    write(out/'spike_host_windows.csv',spike_windows, ['phase','condition','run','imsi','pdu_ms','pdu_start_utc','pdu_end_utc','host_samples_in_pdu','cpu_busy_peak_pct','cpu_psi_some_peak_avg10'])
    write(out/'coverage_route_counts.csv',coverage_rows)
    write(out/'coverage_classified_requests.csv',coverage_entries,['phase','nf','timestamp','request','response_code','response_flags','upstream_host','upstream_cluster','classification'])
    main_rows=[]
    for phase in PHASES:
        for condition in CONDITIONS:
            row={'phase':phase,'condition':condition,'concurrent_ues':2,'n_runs':args.runs,'successful_ue_attaches':args.runs*2,'attach_success_rate_pct':100.}
            for metric in METRICS:
                summary=lookup[(phase,condition,metric)]
                for key in ('median_of_run_medians_ms','p95_of_run_medians_ms','sd_of_run_medians_ms'):
                    row[metric.removesuffix('_latency_ms')+'_'+key]=round(summary[key],3)
            for cat in ('open5gs_nf_app','istio_proxy','mongodb','upf'):
                group=[r for r in resources if r['phase']==phase and r['condition']==condition and r['category']==cat]
                for field in ('mean_cpu_millicores','mean_memory_mib'):
                    row[cat+'_median_run_'+field]=round(statistics.median(r[field] for r in group),3) if group else 'not_applicable'
            group=[r for r in cri_rows if r['phase']==phase and r['condition']==condition]
            row['ue_median_run_mean_cpu_millicores']=round(statistics.median(r['mean_cpu_millicores'] for r in group),3)
            row['ue_median_run_mean_working_set_mib']=round(statistics.median(r['mean_working_set_mib'] for r in group),3)
            row['pdu_spikes_ge200ms']=sum(r['phase']==phase and r['condition']==condition for r in spikes)
            row['mtls_config_validated_pct']=next(r['mtls_config_validated_pct'] for r in coverage_rows if r['phase']==phase) if condition=='sbi_mtls_permissive' else 'not_applicable'
            main_rows.append(row)
    write(out/'hasil_utama.csv',main_rows)

    historical=read(out.parent/'variance_mitigation_20261003'/'artifacts'/'historical_reference_2ue_stats.csv')
    historical_rows=[]
    for old in historical:
        for metric,prefix in zip(METRICS,('registration','pdu','total_attach')):
            for phase in PHASES:
                new=lookup[(phase,old['condition'],metric)]
                historical_rows.append({'condition':old['condition'],'metric':metric,'new_phase':phase,'old_n_runs':old['n_runs'],'new_n_runs':new['n_runs'],
                                        'old_median_ms':old[prefix+'_run_median_median'],'new_median_ms':new['median_of_run_medians_ms'],
                                        'old_p95_ms':old[prefix+'_run_median_p95_nearest_rank'],'new_p95_ms':new['p95_of_run_medians_ms'],
                                        'old_sd_ms':old[prefix+'_run_median_sd_sample'],'new_sd_ms':new['sd_of_run_medians_ms']})
    write(out/'historical_comparison.csv',historical_rows)
    lines=['# Hasil mitigasi variasi latency — '+out.name,'',
           f'Kampanye selesai: {len(run_rows)} run, {len(raw_all)} attach UE berhasil (100%). {args.runs} run pada tiap kombinasi kondisi keamanan dan perlakuan host. Hasil ini merupakan pilot deskriptif; keberhasilan eksekusi tidak berarti variasi pasti berkurang.','',
           '## 1. Tujuan', '', 'Menilai perubahan latency ketika service latar dihentikan dan kebijakan frekuensi CPU diubah pada kernel yang sama. Beban tetap 2 UE; setiap run merekreasi hanya pod UE. Konfigurasi keamanan tetap baseline tanpa sidecar dan SBI mTLS PERMISSIVE.','',
           '## 2. Kondisi awal dan checkpoint','',
           'Host Ubuntu 22.04.5, kernel 6.8.0-138-generic, Ryzen 5 5625U (6 core/12 thread), RAM 15 GiB; host bare-metal dual-boot. Governor awal: '+', '.join(sorted(set(state['governors'].values())))+'. Checkpoint logis SQLite/config K3s root-only tersedia di /var/backups/k3s-variance-20261007-095644; ini bukan snapshot VM atau backup penuh PVC.','',
           '## 3. Service dan pemulihan cluster','',
           'Service/timer yang sempat dihentikan: '+', '.join(state['stopped'])+'. Pengindeks file tracker dihentikan: '+str(bool(state.get('tracker_stopped')))+'. Transaksi apt/dpkg dan PackageKit diperiksa sebelum penghentian. Service dan governor dipulihkan otomatis, kesalahan rollback: '+str(state['restore_errors'])+'.','',
           'Akar gangguan preflight: host Wi-Fi memakai 10.11.227.7, tetapi node/API K3s masih mengiklankan 192.168.1.30 yang tidak terpasang di host. Penambahan alias /32 pada lo memulihkan DNS serta akses API/kubelet. NF diperbarui secara berurutan untuk memperbarui sertifikat sidecar/alamat NF yang lama. Alias lokal dipertahankan agar cluster tetap berfungsi; helper memastikan alamat ini sebelum kampanye berikutnya. K3s/kernel/Wi-Fi tidak dihentikan.','',
           '## 4. Pengendalian CPU dan IRQ','',
           'Tahap CPU menggunakan governor performance setelah penghentian service. Affinity/isolasi CPU dan IRQ tidak diubah agar penempatan resource workload Kubernetes tetap sama; distribusi interrupt, softirq, affinity proses, dan frekuensi dicatat. Uji ini menguji kebijakan frekuensi CPU, bukan membuktikan pengaruh CPU isolation atau IRQ affinity.','',
           '## 5. Preflight','',
           'Dua UE berhasil Registration dan PDU Session sebelum kampanye. Metrik pod tersedia, gNB–AMF/SCTP tersambung. Status Ready/restart NF dibandingkan sebelum/sesudah setiap run. Setiap UE baru memiliki restartCount=0 pada run terukur. Restart sebelum warm-up untuk pemulihan/konfigurasi tidak dihitung sebagai run. Attach akhir setelah pemulihan host: '+str(sum(r['success'] for r in state['restored_attach']))+'/2.','',
           '## 6. Hasil 2 UE','',
           'Unit analisis utama adalah run: median dua UE dihitung per run; tabel menampilkan median, nearest-rank p95, dan sample SD dari lima median per run. Dengan n=5, p95 antarrun adalah nilai maksimum sampel. P95 dalam-run (interpolasi linear) ada di run_level.csv.','',
           '| Perlakuan | Kondisi | Metrik | Median (ms) | p95 (ms) | SD (ms) |','|---|---|---|---:|---:|---:|']
    for r in summaries:
        lines.append(f"| {NAMES[r['phase']]} | {r['condition']} | {r['metric']} | {r['median_of_run_medians_ms']:.2f} | {r['p95_of_run_medians_ms']:.2f} | {r['sd_of_run_medians_ms']:.2f} |")
    lines+=['','## 7. Perbandingan sebelum/sesudah dan historis','', 'Data historis 20 run dibandingkan memakai definisi statistik yang sama di historical_comparison.csv. Karena sesi/waktu serta jumlah run berbeda, selisih terhadap data lama tidak membuktikan efek kausal mitigasi. Bukti perubahan pada sesi sekarang ada di effects.csv; overhead mTLS per perlakuan ada di overhead.csv.','',
            '## 8. Spike PDU','',f'PDU >=200 ms ditemukan pada {len(spikes)} attach UE. Daftar per UE/run ada di spikes_pdu_ge200ms.csv; sampel CPU/PSI pada interval PDU ada di spike_host_windows.csv.','']
    for phase in PHASES:
        lines.append(f"- {NAMES[phase]}: {sum(r['phase']==phase for r in spikes)} spike UE.")
    lines+=['', 'Pencocokan log mengukur selang UE mengirim Registration Complete sampai AMF mencatat Registration complete; hasil per UE ada di registration_complete_path.csv. Jeda yang berada sebelum AMF memproses Registration Complete dapat masuk ke metrik PDU berbasis timestamp UE. RRC start spread dan no-SI per run ada di startup_timing_by_run.csv; dua UE pada satu run tidak selalu memulai RRC pada waktu yang sama.','', '## 9. Interpretasi','']
    for r in path_timings:
        if float(r['pdu_latency_ms'])>=200:
            lines.append(f"- Spike {r['phase']}/{r['condition']}/run {r['run']}/IMSI {r['imsi']}: PDU {r['pdu_latency_ms']} ms; UE RegComplete→log AMF {r['send_to_amf_log_ms']} ms; AMF Complete→UE PDU sukses {r['amf_complete_to_ue_pdu_success_ms']} ms; selisih awal RRC dua UE {r['rrc_start_spread_ms']} ms.")
    for condition in CONDITIONS:
        for phase,ref in [('02_services_paused','01_original'),('03_services_paused_performance','02_services_paused')]:
            r=next(x for x in effects if x['condition']==condition and x['metric']=='total_attach_latency_ms' and x['reference_phase']==ref and x['treatment_phase']==phase)
            lines.append(f"- {condition}, {NAMES[phase]} terhadap {NAMES[ref]}: median {r['median_of_run_medians_ms_change_pct']}%, p95 {r['p95_of_run_medians_ms_change_pct']}%, SD {r['sd_of_run_medians_ms_change_pct']}% (angka negatif berarti turun).")
    lines+=['','Penghentian service dan performance governor telah diuji, tetapi sumber spike belum dapat dipastikan dari pilot ini. CPU host yang rendah pada satu sampel tidak meniadakan jeda scheduling singkat, dan IRQ count bukan ukuran latency IRQ. Trace host 100 ms serta CRI 500 ms bersifat pendukung; tidak cukup untuk mengisolasi causality di jalur UE–gNB–AMF/SMF/UPF.','',
            'Cakupan keamanan dihitung ulang pada outbound request HTTP SBI port 7777 yang menerima respons tanpa flag kegagalan transport, memakai satu parser untuk semua perlakuan. Route mTLS diverifikasi terhadap konfigurasi TLS dan metadata endpoint dari Envoy; plaintext memakai PassthroughCluster. Kegagalan transport/unknown disimpan terpisah (HTTP 4xx/5xx tanpa kegagalan transport tetap dapat memakai TLS), retry dan background traffic tetap tercakup. Ini verifikasi berbasis konfigurasi + keberhasilan request, bukan packet capture. Definisi ini berbeda dari coverage lama berbasis hitungan semua nama cluster, sehingga persentase lama tidak boleh langsung dibandingkan.','',
            '| Perlakuan | mTLS terverifikasi konfigurasi | Plaintext | Unknown | Gagal | Cakupan (%) |','|---|---:|---:|---:|---:|---:|']
    for r in coverage_rows:
        lines.append(f"| {NAMES[r['phase']]} | {r['mtls_config_validated']} | {r['plaintext_route']} | {r['unknown']} | {r['failed_request']} | {r['mtls_config_validated_pct']} |")
    lines+=['','## 10. Keterbatasan dan langkah berikutnya','',
            'Lima run per kombinasi cukup untuk pilot yang diminta, tetapi estimasi tail dan SD belum presisi. Urutan host treatment tetap (awal, service, performance) sehingga waktu, suhu, dan cache bisa memengaruhi perbandingan. Metrics Server mengukur CPU NF/sidecar dengan jendela scrape tersendiri dan dapat menampilkan nilai cache; tidak dipakai sebagai bukti CPU spike milidetik. Resource UE memakai sampel CRI yang ditautkan dengan nama pod setiap run; jendela mencakup recreasi pod dan pengumpulan attach.','',
            'Kesimpulan harus mengikuti angka, termasuk apabila SD/p95 meningkat atau spike masih ada. Jangan menyebut SBI PERMISSIVE sebagai mTLS penuh. Tidak ada pengujian PREEMPT_RT, AKS, atau perubahan jumlah UE pada kampanye ini. Data lama tidak ditimpa. Tidak perlu menambah pengulangan tanpa batas; eksperimen affinity atau kernel hanya diperlukan bila menjadi pertanyaan penelitian baru.','',
            'Dasar umum: [isolasi CPU Linux](https://docs.kernel.org/admin-guide/cpu-isolation.html) menjelaskan kebutuhan housekeeping dan trade-off; [CPUFreq](https://docs.kernel.org/admin-guide/pm/cpufreq.html) menjelaskan kebijakan frekuensi; [PREEMPT_RT](https://docs.kernel.org/core-api/real-time/theory.html) mengurangi latency penjadwalan tetapi tidak menjamin semua latency end-to-end hilang; [Google Benchmark](https://github.com/google/benchmark/blob/main/docs/user_guide.md) membahas warm-up dan statistik pengulangan.','',
            '## Artefak dan pemulihan','',
            '- CSV utama: comparison.csv, effects.csv, run_level.csv, resource_by_run.csv, ue_cri_resource_by_run.csv, overhead.csv, historical_comparison.csv.','- Spike dan coverage: spikes_pdu_ge200ms.csv, spike_host_windows.csv, coverage_route_counts.csv, coverage_classified_requests.csv.','- Raw/log per perlakuan di 01_original/, 02_services_paused/, 03_services_paused_performance/.','- State dan bukti pemulihan di treatment_state.json dan artifacts/restored_host.txt.','',
            'Jika pemulihan manual diperlukan: `sudo python3 scripts/restore_variance_host.py results/'+out.name+'/treatment_state.json`. Alias lokal hanya dilepas setelah alamat node tersedia pada interface lain; melepasnya saat IP Wi-Fi berbeda akan memutus akses internal cluster lagi.','']
    report=out.parent.parent/'reports'/('variance_mitigation_'+out.name.removeprefix('variance_mitigation_')+'.md')
    if report.exists(): raise SystemExit('Refusing to overwrite an existing report')
    report.write_text('\n'.join(lines))
    print(report)
    print(json.dumps({'runs':len(run_rows),'successful_ue_attaches':len(raw_all),'pdu_spikes':len(spikes),'coverage':coverage_rows},indent=2))

if __name__=='__main__': main()
