import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from analyze_variance_mitigation import time_of,cri_cpu_mean,mutual_tls_socket

class ResourceParsingRegression(unittest.TestCase):
    def test_cri_nanosecond_prefix_is_accepted_on_python310(self):
        parsed=time_of('2026-10-07T10:40:52.513540055+07:00')
        self.assertEqual(parsed.microsecond,513540)
        self.assertEqual(parsed.utcoffset().total_seconds(),25200)

    def test_cpu_counter_rate_when_cri_instantaneous_rate_is_absent(self):
        samples=[{'cri_cpu_timestamp_ns':'1000000000','cpu_core_nanoseconds':'10000000.0','cpu_millicores':''},
                 {'cri_cpu_timestamp_ns':'2000000000','cpu_core_nanoseconds':'20000000.0','cpu_millicores':''}]
        cpu,intervals=cri_cpu_mean(samples)
        self.assertEqual(cpu,10)
        self.assertEqual(intervals,1)

    def test_server_tls_alone_is_not_labelled_mutual_tls(self):
        socket={'name':'envoy.transport_sockets.tls','typed_config':{'common_tls_context':{}}}
        self.assertFalse(mutual_tls_socket(socket))
        socket['typed_config']['common_tls_context']={'tls_certificate_sds_secret_configs':[{'name':'default'}],
            'combined_validation_context':{'validation_context_sds_secret_config':{'name':'ROOTCA'}}}
        self.assertTrue(mutual_tls_socket(socket))

    def test_cached_duplicate_counter_is_not_reported_as_zero_cpu(self):
        sample={'cri_cpu_timestamp_ns':'1000000000','cpu_core_nanoseconds':'10000000.0'}
        with self.assertRaises(ValueError): cri_cpu_mean([sample,sample])

if __name__=='__main__': unittest.main()
