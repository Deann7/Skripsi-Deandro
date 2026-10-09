# Execution notes

- The executed driver/base sources were copied to code_snapshot before subsequent project hardening.
- Baseline's first warm-up was excluded and failed: a new gNB successfully associated to the draining AMF, then lost SCTP when that AMF terminated (NG Setup 03:34:33 UTC, association shutdown 03:34:59 UTC). No measured run had begun.
- After the AMF service had a single stable current endpoint, the gNB pod was recreated during warm-up. No host service/governor treatment was active at that point.
- Project hardening adds wait_amf_endpoint_stable() before gNB recreation and excludes terminating UE pods when selecting the new UE. Existing CSVs remain unchanged. The live study uses its already-loaded code; any manual preflight correction is recorded separately.
