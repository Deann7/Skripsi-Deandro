# IEEE conference paper for Overleaf

The current manuscript source is `main.tex`. It has one author and uses the supplied IEEEtran conference template. Diagrams and plots are drawn in LaTeX; no external figure files are required. Upload `main.tex` directly to Overleaf or use `paper_ieee_overleaf.zip`.

The paper is framed as a measurement guideline for service-mesh evaluation in a Kubernetes 5G core and is demonstrated only on the on-premises Open5GS/UERANSIM testbed. It reports the 1–32 UE load sweep, a two-UE host-control pilot, and a separate eight-UE mTLS A–B–A intervention on the active SCTP delayed-SACK setting. AKS results are intentionally reserved for the thesis and are excluded from this paper.

The delayed-SACK results support a strong, reversible trigger for the PDU latency tail in the eight-UE mTLS campaign: the median across-run PDU p95 changed from 147.5 ms at 200 ms to 49.5 ms at 20 ms, then to 53.0 ms after restoring 200 ms; PDU observations ≥200 ms numbered 5/80, 0/80, and 2/80. The paper explicitly separates those events from the earlier two-UE baseline spikes, which were not packet-captured in the same campaign. It limits the causal claim because the NGAP payload was not fully decoded and the blocks were sequential.

The manuscript distinguishes run-level summaries, Open5GS application and Envoy resource use, and measured security coverage. It does not claim that PERMISSIVE encrypts all SBI traffic or that the measured baseline-to-mesh difference isolates cryptographic mTLS cost.

The source has been checked for internal citation-key consistency and balanced LaTeX environments. A TeX engine is not installed in the current environment, so the revised source has not been compiled locally and no current preview PDF is included. Compile with pdfLaTeX on Overleaf and review pagination, table widths, references, and warnings before sharing or submission. The archived preview, if present in `archive/`, predates this revision and must not be used as the current paper.

The IEEE conference class is not a journal-specific template. Select a venue and check its scope, template, length limits, and publication policies before submission; a format alone does not establish acceptance or indexing.
