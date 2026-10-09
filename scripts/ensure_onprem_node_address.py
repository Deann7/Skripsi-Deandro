#!/usr/bin/env python3
"""Keep the existing local K3s node IP reachable after a Wi-Fi change.
Read-only by default. --apply adds a missing configured IP to lo without
restarting K3s or changing Wi-Fi. The alias lasts until reboot.
"""
import argparse, json, os, subprocess


def ensure(apply=False):
    def cmd(*args):
        return subprocess.check_output(args,text=True).strip()
    server=cmd('kubectl','config','view','--minify','-o','jsonpath={.clusters[0].cluster.server}')
    if server not in ('https://127.0.0.1:6443','https://localhost:6443'):
        raise RuntimeError('Refusing to change host addressing for a non-local kube context')
    nodes=json.loads(cmd('kubectl','get','nodes','-o','json'))['items']
    if len(nodes)!=1 or nodes[0]['metadata']['name']!='dean-modern-14-c5m':
        raise RuntimeError('Not the expected single-node on-prem K3s cluster')
    node_ip=next(a['address'] for a in nodes[0]['status']['addresses'] if a['type']=='InternalIP')
    if node_ip!='192.168.1.30': raise RuntimeError('Unexpected node IP; manual review required')
    addresses=json.loads(cmd('ip','-j','address','show'))
    local={a['local'] for interface in addresses for a in interface.get('addr_info',[]) if a['family']=='inet'}
    if node_ip in local:
        return {'node_ip':node_ip,'local_ipv4':sorted(local),'change':'none; configured IP already assigned'}
    if not apply:
        raise RuntimeError(f'K3s advertises {node_ip}, but host addresses are {sorted(local)}. Run this script as root with --apply to add the local alias.')
    if os.geteuid()!=0: raise RuntimeError('--apply requires root')
    subprocess.run(['ip','address','add',node_ip+'/32','dev','lo'],check=True)
    return {'node_ip':node_ip,'local_ipv4_before':sorted(local),'change':'added /32 alias on lo',
            'undo_command':'sudo ip address del '+node_ip+'/32 dev lo'}

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--apply',action='store_true')
    args=p.parse_args(); print(json.dumps(ensure(args.apply),indent=2))
