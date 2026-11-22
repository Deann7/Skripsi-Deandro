"""E1–E3 on the local k3s testbed. Run from Linux root; restores saved settings."""
import argparse
import csv
import ctypes
import json
import os
import re
import signal
import socket
import struct
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'scripts'))
import run_onprem_load_sweep as base

NS = 'open5gs'
INJECT = 'sidecar.istio.io/inject'
BLOCKS = ('A', 'B', 'C', 'C', 'B', 'A')
NAME = {'A':'baseline_no_mtls','B':'sidecar_plaintext','C':'sbi_mtls_permissive'}
PEER = 'open5gs-strict-mtls'
DRS = [f'skripsi-e1-{nf}' for nf in base.SIDECAR_NFS]
IPPROTO_SCTP = 132
SCTP_DELAYED_SACK = 16  # Linux SCTP_DELAYED_ACK_TIME UAPI
SYS_PIDFD_GETFD_X86_64 = 438

def kube(*args, **kwargs):
    return base.kubectl('-n',NS,*args,**kwargs)

def kjson(*args):
    return json.loads(kube(*args,'-o','json'))

def dump(path,value):
    path.write_text(json.dumps(value,indent=2,ensure_ascii=False)+'\n')

def add(path,rows,fields):
    exists=path.exists()
    with path.open('a',newline='') as f:
        writer=csv.DictWriter(f,fields)
        if not exists:
            writer.writeheader()
        writer.writerows(rows)

def wait(fn, seconds=60):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        value=fn()
        if value:
            return value
        time.sleep(2)
    raise RuntimeError(f'Preflight timed out: {fn.__name__}')

def pods():
    return [p for p in kjson('get','pods')['items'] if not p['metadata'].get('deletionTimestamp') and
            p.get('status',{}).get('phase') not in ('Succeeded','Failed')]

def snapshot():
    dp={p['metadata']['name']:p['spec']['template'] for p in kjson('get','deploy')['items']}
    return {'context':base.kubectl('config','current-context').strip(),
            'peer_spec':kjson('get','peerauthentication',PEER)['spec'],
            'destination_rules_existing':[i['metadata']['name'] for i in kjson('get','destinationrule')['items']],
            'nf_inject':{n:dp[n]['metadata'].get('annotations',{}).get(INJECT) for n in base.NF_DEPLOYMENTS},
            'ue_args':dp[base.UE_DEPLOYMENT]['spec']['containers'][0]['args'],
            'pods':[{'name':p['metadata']['name'],'containers':p['status'].get('containerStatuses',[]) and
                     [{'name':x['name'],'ready':x['ready'],'restarts':x['restartCount']} for x in p['status']['containerStatuses']]}
                    for p in pods()]}

def guard():
    server=base.kubectl('config','view','--minify','-o','jsonpath={.clusters[0].cluster.server}').strip()
    nodes=json.loads(base.kubectl('get','nodes','-o','json'))['items']
    assert server=='https://127.0.0.1:6443' and len(nodes)==1,'Not the local testbed'
    node=nodes[0]
    info=node['status']['nodeInfo']
    assert 'k3s' in info['kubeletVersion'] and 'Ubuntu' in info['osImage']
    assert any(c['type']=='Ready' and c['status']=='True' for c in node['status']['conditions'])

def set_peer(spec):
    kube('patch','peerauthentication',PEER,'--type=json','-p',
         json.dumps([{'op':'replace','path':'/spec','value':spec}]))

def set_rules(enabled):
    if enabled:
        for nf,name in zip(base.SIDECAR_NFS,DRS):
            kube('create','-f','-',input_text=json.dumps({'apiVersion':'networking.istio.io/v1',
                 'kind':'DestinationRule','metadata':{'name':name,'namespace':NS},
                 'spec':{'host':f'open5gs-{nf}-sbi.open5gs.svc.cluster.local','trafficPolicy':{'tls':{'mode':'DISABLE'}}}}))
    else:
        kube('delete','destinationrule',*DRS,'--ignore-not-found=true')

def configure_core(annotations, restart=True):
    order=('nrf','udr','pcf','udm','ausf','nssf','smf','bsf','scp','amf')
    for nf in order:
        name=f'open5gs-{nf}'
        old=kjson('get','deployment',name)['spec']['template']['metadata'].get('annotations',{}).get(INJECT)
        if old!=annotations[name]:
            base.patch_deployment(name,{'spec':{'template':{'metadata':{'annotations':{INJECT:annotations[name]}}}}})
        elif restart:
            kube('rollout','restart',f'deployment/{name}')
        else:
            continue
        base.wait_rollout(name,timeout=160)
    base.wait_amf_endpoint_stable()
    kube('delete','pod','-l','app.kubernetes.io/component=gnb','--wait=false')
    kube('wait','--for=condition=Ready','pod','-l','app.kubernetes.io/component=gnb','--timeout=160s')
    def ng_ready():
        p=[p for p in pods() if p['metadata']['labels'].get('app.kubernetes.io/component')=='gnb']
        if len(p)!=1: return False
        logs=kube('logs',p[0]['metadata']['name'],'-c','gnodeb',check=False)
        return 'NG Setup procedure is successful' in logs and 'SCTP connection established' in logs
    wait(ng_ready)
    time.sleep(10)

def clusters(istioctl, state, out):
    target={f'open5gs-{nf}-sbi.open5gs.svc.cluster.local' for nf in base.SIDECAR_NFS}
    nf_pods=[p for p in pods() if any(p['metadata']['name'].startswith(n+'-') for n in base.NF_DEPLOYMENTS)]
    assert len(nf_pods)==10
    sidecars=[p['metadata']['name'] for p in nf_pods if any(c['name']=='istio-proxy' for c in p['spec']['containers'])]
    if state=='A':
        assert not sidecars
        dump(out,{'sidecar_pods':sidecars})
        return
    assert len(sidecars)==10
    def inspect(pod):
        raw=subprocess.run([istioctl,'proxy-config','clusters',pod,'-n',NS,'-o','json'],
                           check=True,text=True,capture_output=True,timeout=25).stdout
        selected=[x for x in json.loads(raw) if x.get('name','').split('|')[-1] in target and x['name'].startswith('outbound|')]
        tls=[x['name'] for x in selected if 'transport_sockets.tls' in json.dumps(x)]
        return {'pod':pod,'clusters':[x['name'] for x in selected],'tls_capable':tls}
    def check():
        with ThreadPoolExecutor(max_workers=5) as pool:
            rows=list(pool.map(inspect,sidecars))
        expected=all(r['clusters'] for r in rows)
        matched=all(not r['tls_capable'] for r in rows) if state=='B' else any(r['tls_capable'] for r in rows)
        if expected and matched:
            dump(out,{'peer_spec':kjson('get','peerauthentication',PEER)['spec'],'xds':rows})
            return True
        return False
    wait(check)

def run_attach(load, log_dir, capture=False):
    start=base.iso_now()
    tcp=None
    filename=log_dir/'ngap.pcap'
    with (log_dir/'capture.txt').open('w') as stderr:
        if capture:
            tcp=subprocess.Popen(['tcpdump','-i','any','-nn','-s','256','-U','-Z','root','-w',str(filename),
                                  'sctp port 38412'],stdout=subprocess.DEVNULL,stderr=stderr)
            time.sleep(.45)
            if tcp.poll() is not None: raise RuntimeError('tcpdump did not start')
        try:
            rows=base.one_attach(load,timeout=35)
            ue=base.get_ue_pod()
        finally:
            if tcp is not None:
                tcp.send_signal(signal.SIGINT)
                tcp.wait(timeout=12)
    def keep(item):
        target,container,fname=item
        args=['logs',target,f'--since-time={start}','--timestamps=true']
        if container: args+=['-c',container]
        (log_dir/fname).write_text(kube(*args,check=False,timeout=20))
    targets=[(ue,None,'ue.log'),('deployment/open5gs-amf','open5gs-amf','amf.log'),
             ('deployment/ueransim-gnb','gnodeb','gnb.log')]
    with ThreadPoolExecutor(max_workers=3) as pool: list(pool.map(keep,targets))
    metrics=kube('top','pods','--containers','--no-headers',check=False)
    (log_dir/'resource.txt').write_text(metrics)
    state=kjson('get','pod',ue)['status']['containerStatuses']
    dump(log_dir/'ue_status.json',[{'name':x['name'],'ready':x['ready'],'restartCount':x['restartCount']} for x in state])
    return rows,start,base.iso_now(),ue

@contextmanager
def amf_socket():
    if os.uname().machine!='x86_64': raise RuntimeError('pidfd syscall number validated only on x86_64')
    amf=[p for p in pods() if p['metadata']['name'].startswith('open5gs-amf-')]
    gnb=[p for p in pods() if p['metadata']['labels'].get('app.kubernetes.io/component')=='gnb']
    assert len(amf)==len(gnb)==1
    aip,gip=[p[0]['status']['podIP'] for p in (amf,gnb)]
    pid=int(subprocess.check_output(['pgrep','-x','open5gs-amfd'],text=True).strip())
    proc=Path('/proc')/str(pid)
    assoc=[]
    for ln in (proc/'net/sctp/assocs').read_text().splitlines()[1:]:
        words=ln.replace('*','').split()
        if len(words)>15 and words[11]=='38412' and aip in words and gip in words:
            assoc.append(words)
    if len(assoc)!=1: raise RuntimeError('No unique gNB association')
    inode=assoc[0][10]
    fd=next(int(p.name) for p in (proc/'fd').iterdir() if os.readlink(p)==f'socket:[{inode}]')
    libc=ctypes.CDLL(None,use_errno=True)
    pidfd=os.pidfd_open(pid)
    try:
        duplicate=libc.syscall(SYS_PIDFD_GETFD_X86_64,pidfd,fd,0)
        if duplicate<0: raise OSError(ctypes.get_errno(),os.strerror(ctypes.get_errno()))
    finally:
        os.close(pidfd)
    with socket.socket(fileno=duplicate) as sock:
        yield sock, {'pid':pid,'amf_ip':aip,'gnb_ip':gip,'gnb_port':int(assoc[0][12]),'inode':inode}

def option(sock,delay=None):
    old=struct.unpack('=III',sock.getsockopt(IPPROTO_SCTP,SCTP_DELAYED_SACK,12))
    if delay is not None:
        sock.setsockopt(IPPROTO_SCTP,SCTP_DELAYED_SACK,struct.pack('=III',old[0],delay,old[2]))
        new=option(sock)
        if new[1:]!=(delay,old[2]): raise RuntimeError(f'SCTP readback mismatch: {new}')
        return new
    return old

FIELDS=['kampanye','platform','kondisi','n_ue','run_id','ue_id','reg_ms','pdu_ms','total_ms','sukses','sack_ms','blok','timer_ms','mulai_utc','selesai_utc','pod','alasan_gagal']

def measured(root,exp,condition,block,load,timer='',offset=0):
    for j in range(1,11):
        rid=f'{exp}_{block}_{offset+j:02d}'
        folder=root/'runs'/rid
        folder.mkdir(parents=True)
        rows,start,finish,pod=run_attach(load,folder,capture=exp in ('E2','E3'))
        add(root/'per_ue_baru.csv',[dict(zip(FIELDS,(exp,'on-premises',condition,load,rid,r['imsi'],
            r['registration_latency_ms'],r['pdu_latency_ms'],r['total_attach_latency_ms'],r['success'],'',
            block,timer,start,finish,pod,r['failure_reason']))) for r in rows],FIELDS)
        print(f'{base.iso_now()} {rid} attach {sum(r["success"] for r in rows)}/{load}',flush=True)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--probe',action='store_true')
    ap.add_argument('--output',type=Path)
    ap.add_argument('--only',choices=['E2','E3','sack'],help='Start baseline for only the specified SCTP campaign(s)')
    a=ap.parse_args()
    guard()
    if a.probe:
        with amf_socket() as (sock,details): print(details,option(sock))
        return
    out=a.output
    out.mkdir(parents=True,exist_ok=False)
    initial=snapshot()
    dump(out/'initial.json',initial)
    assert initial['peer_spec']['mtls']['mode']=='PERMISSIVE'
    assert not initial['destination_rules_existing'], 'Table already has destination rules'
    assert int(initial['ue_args'][-1])==2
    istioctl='/home/dean/istio-1.24.2/bin/istioctl'
    active=None
    own_rules=False
    changed=False
    results={}
    try:
        print('Preflight: PEER PERMISSIVE, warm attach 2 UE',flush=True)
        base.successful_warmup(2)
        out.joinpath('preflight.txt').write_text('Attach 2/2\n')
        if a.only:
            changed=True
            configure_core({n:'false' for n in base.NF_DEPLOYMENTS})
        for i,state in enumerate(() if a.only else BLOCKS,1):
            print(f'{base.iso_now()} E1 block {i} ({state})',flush=True)
            changed=True
            if own_rules:
                set_rules(False)
                own_rules=False
            if state=='B':
                own_rules=True
                set_rules(True)
            set_peer({'mtls':{'mode':'DISABLE'}} if state=='B' else initial['peer_spec'])
            if state!=active:
                config={n:('false' if state=='A' else initial['nf_inject'][n]) for n in base.NF_DEPLOYMENTS}
                configure_core(config)
            active=state
            clusters(istioctl,state,out/f'E1_{i}_{state}_xds.json')
            base.successful_warmup(2)
            measured(out,'E1',NAME[state],f'{i}_{state}',2,offset=(10 if i>=4 else 0))
        if not a.only:
            results['E1']='completed'
        for exp,load in [('E2',1),('E3',2)]:
            if a.only not in (None,'sack',exp): continue
            try:
                base.set_ue_count(load)
                base.successful_warmup(load)
                with amf_socket() as (sock,details):
                    orig=option(sock)
                    if orig[1]!=200: raise RuntimeError(f'Expected original 200 ms, got {orig}')
                    try:
                        for block,timer in [('A',200),('B',20),('A2',200)]:
                            val=option(sock,timer)
                            print(f'{base.iso_now()} {exp} {block} readback={val}',flush=True)
                            dump(out/f'{exp}_{block}_socket.json',dict(details,readback=val,timestamp=base.iso_now()))
                            measured(out,exp,NAME['A'],block,load,timer)
                    finally:
                        dump(out/f'{exp}_socket_restored.json',dict(details,readback=option(sock,orig[1]),timestamp=base.iso_now()))
                results[exp]='completed'
            except Exception as exc:
                results[exp]=f'failed: {exc}'
                print(f'{exp}: {exc}',flush=True)
    except Exception as exc:
        key=a.only or 'E1'
        results[key]=f'interrupted: {exc}'
        print(results[key],flush=True)
    finally:
        try:
            if changed:
                if own_rules: set_rules(False)
                set_peer(initial['peer_spec'])
                configure_core(initial['nf_inject'])
                base.patch_deployment(base.UE_DEPLOYMENT,{'spec':{'template':{'spec':{'containers':[{
                    'name':'ues','args':initial['ue_args']}]}}}})
                base.wait_rollout(base.UE_DEPLOYMENT)
                base.successful_warmup(2)
            final=snapshot()
            keys=('peer_spec','destination_rules_existing','nf_inject','ue_args')
            matching={k:final[k]==initial[k] for k in keys}
            assert all(matching.values()),matching
            assert all(c['ready'] for pod in final['pods'] for c in pod['containers'])
            dump(out/'final.json',dict(final,matched_initial=matching,attach_verified_2of2=True))
            results['restoration']='verified'
        except Exception as exc:
            results['restoration']=f'failed: {exc}'
            print(results['restoration'],flush=True)
        dump(out/'status.json',results)
        print(results,flush=True)
        uid=int(os.environ.get('SUDO_UID',os.getuid()))
        gid=int(os.environ.get('SUDO_GID',os.getgid()))
        for path in [out,*out.rglob('*')]:
            os.chown(path,uid,gid)

def cancel(sig,frame):
    raise InterruptedError(f'signal {sig}')

if __name__=='__main__':
    signal.signal(signal.SIGTERM,cancel)
    signal.signal(signal.SIGINT,cancel)
    main()
