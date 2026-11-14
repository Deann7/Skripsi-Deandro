# Internal reviewer assessment — revised measurement-guideline paper

**Current assessment:** coherent on-premises methodological case study suitable for supervisor review. It is not yet submission-ready: the revised LaTeX has not been compiled locally because no TeX engine is installed, and external replication of the proposed guideline remains absent.

## Contribution and scope

The manuscript presents a practical evaluation sequence for service mesh in a Kubernetes 5G core: define protocol and security scope, preflight the attach path, make the run the statistical unit, sweep UE load, separate NF and proxy resources, and investigate tail events before assigning a cause. AKS measurements are intentionally excluded from the paper per the supervisor's direction and remain part of the thesis.

The empirical demonstration uses on-premises Open5GS, UERANSIM, k3s, and Istio. It includes the initial two-UE baseline/mesh comparison, 1–32 UE load sweep, host-control pilot, and a separate eight-UE mTLS SCTP A–B–A intervention. The 32-UE point remains identified as a separate acquisition session.

## Delayed-SACK interpretation

The new A–B–A evidence materially strengthens the paper's tail-event analysis. At 200/20/200 ms, the median across-run within-run PDU p95 was 147.5/49.5/53.0 ms; PDU observations ≥200 ms were 5/80, 0/80, and 2/80. Packet-level DATA-to-SACK p95 moved from about 207 ms to about 21 ms and returned to about 207 ms. All 240 UE attaches succeeded. The manuscript calls delayed SACK a strong trigger in this specific eight-UE mTLS testbed, not a deterministic or universal cause.

The earlier two-UE baseline host-control spikes remain a separate unresolved observation because that event was not packet-captured in the same campaign. The intervention's packet snap length also did not permit full NGAP payload decoding. The sequential A–B–A order and ten runs per block limit generalization.

## Remaining risks

1. The guideline is demonstrated on one testbed and has not been externally validated.
2. Baseline versus PERMISSIVE mesh does not isolate cryptographic cost; proxy, routing, and partial plaintext paths remain part of the measured treatment.
3. The load-sweep and host-control campaigns are sequential, and five-run p95 values are coarse.
4. Historical load-sweep Envoy logs were not retained, so coverage estimates from different sessions cannot be directly compared.
5. The revised paper source needs a full pdfLaTeX compile on Overleaf, including visual review of the new intervention table and final page flow.

## Verification performed

- Removed AKS-specific results and platform-comparison claims from the paper text.
- Added the delayed-SACK intervention, run-level summary, packet timing, limits, and primary references.
- Confirmed every `\\cite{}` key has a bibliography item and every bibliography item is cited.
- Confirmed LaTeX `begin`/`end` environment counts are balanced.
- No current PDF preview was generated; any archived preview predates this revision.
