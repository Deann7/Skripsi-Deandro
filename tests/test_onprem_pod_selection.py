"""Regression checks for draining pods still reported Running/rollout complete."""
import json,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import run_onprem_load_sweep as base


def pod(name,draining=False):
    return {'metadata':{'name':name,**({'deletionTimestamp':'2026-10-07T03:34:30Z'} if draining else {})},
            'status':{'phase':'Running','containerStatuses':[{'ready':True}]}}


class PodSelectionRegression(unittest.TestCase):
    def test_running_but_draining_ue_is_not_the_current_ue(self):
        with patch.object(base,'kubectl',return_value=json.dumps({'items':[pod('old-ue',True),pod('new-ue')]})):
            self.assertEqual(base.get_ue_pod(),'new-ue')

    def test_amf_rollout_ready_is_insufficient_until_draining_pod_is_gone(self):
        snapshots=[[pod('old-amf',True),pod('new-amf')],[pod('new-amf')]]
        def query(*args,**kwargs):
            if 'pods' in args: return json.dumps({'items':snapshots.pop(0)})
            return json.dumps({'items':[{'endpoints':[{'targetRef':{'name':'new-amf'},'conditions':{'terminating':False}}]}]})
        with patch.object(base,'kubectl',side_effect=query),patch.object(base.time,'sleep') as sleep:
            base.wait_amf_endpoint_stable(timeout=5)
            sleep.assert_called_once_with(1)
            self.assertFalse(snapshots)

    def test_old_service_target_prevents_restart_even_if_new_amf_is_ready(self):
        def query(*args,**kwargs):
            if 'pods' in args: return json.dumps({'items':[pod('new-amf')]})
            return json.dumps({'items':[{'endpoints':[{'targetRef':{'name':'old-amf'},'conditions':{'terminating':False}}]}]})
        with patch.object(base,'kubectl',side_effect=query),patch.object(base.time,'sleep'),patch.object(base.time,'monotonic',side_effect=[0,0,2]):
            with self.assertRaises(TimeoutError): base.wait_amf_endpoint_stable(timeout=1)

if __name__=='__main__': unittest.main()
