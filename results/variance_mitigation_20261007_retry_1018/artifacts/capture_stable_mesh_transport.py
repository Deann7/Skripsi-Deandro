"""Read-only TLS/endpoint metadata supplement for the unchanged mTLS NF set."""
import json,sys
from pathlib import Path
sys.path.insert(0,'/home/dean/skripsi/scripts')
import run_onprem_load_sweep as base
out=Path('/home/dean/skripsi/results/variance_mitigation_20261007_retry_1018/artifacts')
for nf in base.SIDECAR_NFS:
    data=json.loads(base.kubectl('-n','open5gs','exec','deployment/open5gs-'+nf,'-c','istio-proxy','--','pilot-agent','request','GET','config_dump?include_eds=true'))
    selected=[]; endpoints=[]
    for config in data.get('configs',[]):
        for item in config.get('dynamic_active_clusters',[]):
            cluster=item.get('cluster',{})
            if cluster.get('name','').startswith('outbound|7777|'):
                selected.append({k:cluster[k] for k in ('name','transport_socket','transport_socket_matches') if k in cluster})
        for item in config.get('dynamic_endpoint_configs',[]):
            assignment=item.get('endpoint_config',{})
            if assignment.get('cluster_name','').startswith('outbound|7777|'): endpoints.append(assignment)
    path=out/(nf+'_final_sbi_transport.json')
    with path.open('x') as f:
        json.dump({'captured_at_utc':base.iso_now(),'clusters':selected,'endpoints':endpoints,
                   'note':'NF pod set is unchanged across host treatments; captured after campaign. Compare per-run core_status JSON.'},f,indent=2)
    print(nf,'TLS clusters',len(selected),'endpoint assignments',len(endpoints),flush=True)
