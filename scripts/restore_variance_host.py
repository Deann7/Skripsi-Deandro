#!/usr/bin/env python3
"""Restore host services/governors from a variance campaign's recorded state."""
import argparse,json,os,subprocess
from pathlib import Path
from run_variance_mitigation import userctl
p=argparse.ArgumentParser(); p.add_argument('state',type=Path); args=p.parse_args()
if os.geteuid()!=0: raise SystemExit('Run using sudo')
s=json.loads(args.state.read_text())
for path,value in s['governors'].items():
    f=Path(path)
    if not str(f).startswith('/sys/devices/system/cpu/cpu') or f.name!='scaling_governor': raise SystemExit('Invalid governor path')
    f.write_text(value)
for unit in s.get('stopped',[]):
    if unit not in ('apt-daily.timer','apt-daily-upgrade.timer','unattended-upgrades.service','packagekit.service'): raise SystemExit('Unexpected service')
    subprocess.run(['systemctl','start',unit],check=True)
if s.get('tracker_stopped'): subprocess.run(userctl('start'),check=True)
print('Original governor policies and stopped service states restored. Local K3s IP repair retained.')
