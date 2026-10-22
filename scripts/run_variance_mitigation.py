#!/usr/bin/env python3
"""Controlled 2-UE before/service-pause/governor study; original attach design.
Requires an already healthy on-prem cluster. Host treatments always roll back.
"""
import argparse, csv, json, os, subprocess, sys, threading, time, signal, shutil, hashlib
from pathlib import Path
from datetime import datetime, timezone
import run_onprem_load_sweep as base
import run_onprem_diagnostic_campaign as diagnostic
from ensure_onprem_node_address import ensure


def utc():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')


def command(args, check=True):
    r = subprocess.run(args, text=True, capture_output=True, timeout=60)
    if check and r.returncode:
        raise RuntimeError(f'{args}: {r.stderr.strip()}')
    return r.stdout.strip()


def write_rows(path, rows):
    if not rows:
        return
    exists = path.exists()
    with path.open('a', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        if not exists:
            w.writeheader()
        w.writerows(rows)


def userctl(action):
    return ['runuser', '-u', 'dean', '--', 'env', 'XDG_RUNTIME_DIR=/run/user/1000',
            'DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus', 'systemctl', '--user', action,
            'tracker-miner-fs-3.service']


def snapshot(path):
    commands = [ ['uname', '-a'], ['lscpu'], ['free', '-h'],
                 ['systemctl', 'list-units', '--type=service', '--state=running', '--no-pager'],
                 ['ps', '-eo', 'pid,ppid,comm,pcpu,pmem,psr', '--sort=-pcpu'],
                 ['ip', '-brief', 'address'], ['ip', 'route'],
                 ['kubectl', 'get', 'pods', '-A', '-o', 'wide'], ['kubectl', 'top', 'nodes'],
                 ['kubectl', 'top', 'pods', '-n', 'open5gs', '--containers'] ]
    with path.open('w') as f:
        f.write(utc()+'\n')
        for args in commands:
            f.write('\n'+repr(args)+'\n'+command(args, check=False)+'\n')
        for g in Path('/sys/devices/system/cpu').glob('cpu[0-9]*/cpufreq/scaling_governor'):
            f.write(str(g)+' = '+g.read_text().strip()+'\n')
        for name in ('interrupts', 'softirqs', 'pressure/cpu'):
            f.write('\n/proc/'+name+'\n'+Path('/proc', name).read_text())
    affinity = []
    for p in Path('/proc').glob('[0-9]*'):
        try:
            comm = (p/'comm').read_text().strip()
            if comm in {'k3s-server','containerd','nr-ue','nr-gnb','gnome-shell','firefox','irqbalance'} or comm.startswith('open5gs'):
                allowed = next(x for x in (p/'status').read_text().splitlines() if x.startswith('Cpus_allowed_list:'))
                affinity.append({'pid':int(p.name), 'comm':comm,'allowed_cpus':allowed.split(':',1)[1].strip()})
        except (OSError, StopIteration):
            pass
    path.with_suffix('.affinity.json').write_text(json.dumps(affinity,indent=2))


def host_sampler(path, stop):
    previous = None
    with path.open('w',newline='') as f:
        fields=['sampled_at_utc','cpu_busy_pct','cpu_iowait_pct','irq_count','softirq_count',
                'context_switches','runnable_processes','cpu_psi_some_avg10','mean_frequency_khz','mem_available_kib']
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader()
        while not stop.is_set():
            stat=Path('/proc/stat').read_text().splitlines()
            vals=list(map(int,stat[0].split()[1:9]))
            counters={s.split()[0]:s.split()[1] for s in stat[1:] if s.startswith(('intr ','softirq ','ctxt ','procs_running '))}
            frequencies=[]
            for p in Path('/sys/devices/system/cpu').glob('cpu[0-9]*/cpufreq/scaling_cur_freq'):
                try: frequencies.append(int(p.read_text()))
                except OSError: pass
            psi=Path('/proc/pressure/cpu').read_text().splitlines()[0].split()[1].split('=')[1]
            mem=next(s.split()[1] for s in Path('/proc/meminfo').read_text().splitlines() if s.startswith('MemAvailable:'))
            busy=iowait=''
            if previous:
                delta=[a-b for a,b in zip(vals,previous)]; total=sum(delta)
                if total>0:
                    busy=round(100*(total-delta[3]-delta[4])/total,3); iowait=round(100*delta[4]/total,3)
            previous=vals
            w.writerow(dict(zip(fields,[utc(),busy,iowait,counters.get('intr'),counters.get('softirq'),counters.get('ctxt'),
                                       counters.get('procs_running'),psi,round(sum(frequencies)/len(frequencies),1) if frequencies else '',mem])))
            f.flush(); stop.wait(.1)


def capture_proxy(path, started):
    out=path/'envoy'; out.mkdir()
    for nf in base.SIDECAR_NFS:
        dep='deployment/open5gs-'+nf
        logs=base.kubectl('-n','open5gs','logs',dep,'-c','istio-proxy',f'--since-time={started}',check=False)
        (out/(nf+'.log')).write_text(logs)
        raw=base.kubectl('-n','open5gs','exec',dep,'-c','istio-proxy','--','pilot-agent','request','GET','config_dump?include_eds=true',check=False)
        try:
            data=json.loads(raw); selected=[]
            for config in data.get('configs',[]):
                for item in config.get('dynamic_active_clusters',[]):
                    cluster=item.get('cluster',{})
                    if cluster.get('name','').startswith('outbound|7777|'):
                        selected.append({k:cluster[k] for k in ('name','transport_socket','transport_socket_matches') if k in cluster})
            endpoints=[]
            for config in data.get('configs',[]):
                for item in config.get('dynamic_endpoint_configs',[]):
                    assignment=item.get('endpoint_config',{})
                    if assignment.get('cluster_name','').startswith('outbound|7777|'):
                        endpoints.append(assignment)
            (out/(nf+'_sbi_transport.json')).write_text(json.dumps({'clusters':selected,'endpoints':endpoints},indent=2))
        except json.JSONDecodeError:
            (out/(nf+'_transport_error.txt')).write_text('Unable to parse proxy config; TLS coverage unverified.')


def core_status():
    items=json.loads(base.kubectl('-n','open5gs','get','pods','-o','json'))['items']
    result={}
    for item in items:
        name=item['metadata']['name']
        if item['metadata'].get('deletionTimestamp') or not (name.startswith('open5gs-') or (name.startswith('ueransim-gnb-') and not name.startswith('ueransim-gnb-ues-'))): continue
        containers=item.get('status',{}).get('containerStatuses',[])
        result[name]={'ready': bool(containers) and all(c.get('ready') for c in containers),
                      'restarts':{c['name']:c.get('restartCount',0) for c in containers}}
    return result


def campaign(path, repetitions, condition):
    path.mkdir(exist_ok=True)
    print(f'{utc()} phase={path.name} condition={condition}: warm-up',flush=True)
    base.set_ue_count(2); base.successful_warmup(2)
    snapshot(path/(condition+'_preflight.txt'))
    started=base.iso_now()
    stop=threading.Event(); sampler=threading.Thread(target=host_sampler,args=(path/(condition+'_host_timeseries.csv'),stop),daemon=True)
    sampler.start()
    try:
        for run in range(1,repetitions+1):
            before=core_status()
            rows, diag, metrics = diagnostic.collect_attach(condition,2,run,path)
            after=core_status()
            (path/f'{condition}_run{run:02d}_core_status.json').write_text(json.dumps({'before':before,'after':after},indent=2))
            if before!=after or not all(p['ready'] for p in after.values()):
                raise RuntimeError('Core pod readiness/restart state changed during a measured run')
            observed={r['container'] for r in metrics}
            if not set(base.NF_DEPLOYMENTS).issubset(observed) or (condition=='sbi_mtls_permissive' and 'istio-proxy' not in observed):
                raise RuntimeError('Missing per-container resource measurements; aborting')
            write_rows(path/'ue_raw.csv',rows); write_rows(path/'runs.csv',[diag])
            print(f'{utc()} {path.name} {condition} run={run}: {diag["successful_ues"]}/2; restarts={diag["new_pod_restart_count_after_attach"]}',flush=True)
            if diag['successful_ues']!=2 or diag['new_pod_restart_count_after_attach']!=0 or not diag['new_pod_ready_after_attach']:
                raise RuntimeError('Run failed health checks; aborting treatments and restoring host state')
        if condition=='sbi_mtls_permissive': capture_proxy(path,started)
    finally:
        stop.set(); sampler.join(timeout=10)


def main():
    def interrupted(signum, frame):
        raise KeyboardInterrupt('Termination requested; restoring host treatments')
    signal.signal(signal.SIGTERM, interrupted)
    p=argparse.ArgumentParser(); p.add_argument('--output-dir',required=True); p.add_argument('--repetitions',type=int,default=5)
    args=p.parse_args(); out=Path(args.output_dir)
    if args.repetitions<5: raise SystemExit('Mitigation pilot requires at least five runs per condition')
    if os.geteuid()!=0: raise SystemExit('Run with sudo and the explicit on-prem KUBECONFIG')
    if (out/'treatment_state.json').exists(): raise SystemExit('Refusing to overwrite an existing campaign')
    nodes=json.loads(base.kubectl('get','nodes','-o','json'))['items']
    if len(nodes)!=1 or nodes[0]['metadata']['name']!='dean-modern-14-c5m': raise SystemExit('Refusing non-on-prem cluster')
    out.mkdir(exist_ok=True); (out/'artifacts').mkdir(exist_ok=True)
    (out/'artifacts'/'node_address_preflight.json').write_text(json.dumps(ensure(apply=True),indent=2))
    source_dir=out/'artifacts'/'code_snapshot'; source_dir.mkdir()
    source_files=[Path(__file__),Path(base.__file__),Path(diagnostic.__file__),Path(__file__).with_name('sample_ueransim_cri.py'),Path(__file__).with_name('ensure_onprem_node_address.py')]
    checksums=[]
    for source in source_files:
        target=source_dir/source.name; shutil.copyfile(source,target)
        checksums.append(hashlib.sha256(target.read_bytes()).hexdigest()+'  '+source.name)
    (source_dir/'SHA256SUMS').write_text('\n'.join(checksums)+'\n')
    base.validate_cluster(); base.collect_resources('preflight',2,0)
    units=['apt-daily.timer','apt-daily-upgrade.timer','unattended-upgrades.service','packagekit.service']
    states={u:command(['systemctl','is-active',u],check=False) for u in units}
    tracker=command(userctl('is-active'),check=False)
    governors={str(f):f.read_text().strip() for f in Path('/sys/devices/system/cpu').glob('cpu[0-9]*/cpufreq/scaling_governor')}
    state={'started_at_utc':utc(),'services':states,'tracker':tracker,'governors':governors,'stopped':[],
           'cpu_affinity_or_isolation_applied':False,'irq_affinity_changed':False,'status':'running'}
    out.mkdir(exist_ok=True); snapshot(out/'artifacts'/'healthy_host_before.txt')
    def save():
        temporary=out/'treatment_state.json.tmp'
        temporary.write_text(json.dumps(state,indent=2))
        temporary.replace(out/'treatment_state.json')
    save()
    cri_log=(out/'artifacts'/'cri_sampler.log').open('x')
    cri_process=subprocess.Popen([sys.executable,str(Path(__file__).with_name('sample_ueransim_cri.py')),str(out.resolve())],stdout=cri_log,stderr=subprocess.STDOUT)
    current_condition=None
    try:
        for condition in diagnostic.CONDITIONS:
            # Reset host policies before configuring the next security condition.
            for f,value in governors.items(): Path(f).write_text(value)
            for u in state['stopped']: command(['systemctl','start',u])
            if state.get('tracker_stopped'): command(userctl('start'))
            print(f'{utc()} Configuring {condition}; restoring original host policies',flush=True)
            base.set_condition(condition); current_condition=condition
            campaign(out/'01_original',args.repetitions,condition)
            processes=command(['ps','-eo','comm,args'])
            if any(line.split()[0] in {'apt','apt-get','dpkg','unattended-upgr'} and 'unattended-upgrade-shutdown' not in line for line in processes.splitlines() if line.split()):
                raise RuntimeError('Active package transaction found; service treatment withheld')
            if states.get('packagekit.service')=='active':
                transactions=command(['busctl','--system','call','org.freedesktop.PackageKit','/org/freedesktop/PackageKit','org.freedesktop.PackageKit','GetTransactionList'])
                if transactions!='ao 0': raise RuntimeError('PackageKit has an active transaction; withholding pause')
            for u, status in states.items():
                if status=='active':
                    command(['systemctl','stop',u])
                    if u not in state['stopped']: state['stopped'].append(u)
                    save()
            if tracker=='active':
                command(userctl('stop')); state['tracker_stopped']=True; save()
            state.setdefault('interventions',[]).append({'condition':condition,'stage':'services_paused','at_utc':utc()}); save()
            snapshot(out/'artifacts'/(condition+'_services_paused.txt'))
            time.sleep(15)
            campaign(out/'02_services_paused',args.repetitions,condition)
            if not governors: raise RuntimeError('CPUFreq governor interface unavailable; no CPU treatment performed')
            for f in governors:
                if 'performance' not in (Path(f).parent/'scaling_available_governors').read_text().split():
                    raise RuntimeError('performance governor unavailable; no CPU treatment performed')
            for f in governors: Path(f).write_text('performance')
            state['cpu_treatment']='performance governor; original governors retained for restoration'
            state['interventions'].append({'condition':condition,'stage':'performance_governor','at_utc':utc()}); save()
            snapshot(out/'artifacts'/(condition+'_performance_governor.txt'))
            time.sleep(15)
            campaign(out/'03_services_paused_performance',args.repetitions,condition)
        state['status']='completed'
    except BaseException as exc:
        state['status']='failed'; state['error']=str(exc); raise
    finally:
        restore_errors=[]
        for f,value in governors.items():
            try: Path(f).write_text(value)
            except OSError as exc: restore_errors.append(str(exc))
        for u in state['stopped']:
            try: command(['systemctl','start',u])
            except Exception as exc: restore_errors.append(str(exc))
        if state.get('tracker_stopped'):
            try: command(userctl('start'))
            except Exception as exc: restore_errors.append(str(exc))
        try:
            if current_condition!='sbi_mtls_permissive': base.set_condition('sbi_mtls_permissive')
            base.set_ue_count(2)
            restored_attach=base.one_attach(2)
            state['restored_attach']=restored_attach
            if not all(r['success']==1 for r in restored_attach): restore_errors.append('Final attach preflight failed')
        except Exception as exc: restore_errors.append(str(exc))
        state['restore_errors']=restore_errors; state['finished_at_utc']=utc(); save()
        cri_process.wait(timeout=30); cri_log.close()
        if cri_process.returncode: raise RuntimeError('Simulator resource sampler failed')
        snapshot(out/'artifacts'/'restored_host.txt')
        os.chown(out,1000,1000)
        for f in out.rglob('*'):
            try: os.chown(f,1000,1000)
            except OSError: pass
        print(f'{utc()} Finished: {state["status"]}; restore_errors={restore_errors}',flush=True)

if __name__=='__main__': main()
