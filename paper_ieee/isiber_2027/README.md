# ISIBER 2027 paper package

## Files

- `isiber_2027_paper.docx` — the **7-page** manuscript (supervisor-directed length), prepared in the A4 IEEE Word template linked from the official ISIBER site. Exceeds the site's 6-page limit; see the over-length fee note below.
- `isiber_2027_paper.pdf` — seven-page PDF preview rendered from the DOCX with LibreOffice. It has not been run through IEEE PDF eXpress.
- `isiber_2027_paper_6halaman.docx` / `.pdf` — a parallel **6-page** version, fee-free under the site's stated limit. Same base content as the 7-page file; produced by removing 11 of the supplementary "add detail" paragraphs from the 7-page expansion (kept the two mechanism-explanation paragraphs — PERMISSIVE/PassthroughCluster and SCTP delayed-SACK — and the required paper-organization paragraph; cut the more supplementary worked-examples and asides). Citation integrity re-verified after trimming: [1]–[25] all cited, no orphans. The matching Downloads copy is named `isiber_2027_paper_Deandro (6 halaman).docx` so the two lengths are easy to tell apart at a glance.
- `load_sweep.png` — source chart for Fig. 2 (run-level median attach latency), embedded in the manuscript.
- `fig_mesh_scope.svg` — source diagram for Fig. 1 (service-mesh scope on the testbed), embedded in the manuscript as a rasterized PNG.
- `fig_proxy_cpu.svg` — source chart for Fig. 3 (aggregate proxy CPU by UE count), embedded in the manuscript as a rasterized PNG.

## Venue requirements checked

Source: the official ISIBER 2027 site, **https://isiber.unsia.ac.id/** (organizer: Universitas Siber Asia; sponsor: IEEE Indonesia Section), re-verified 19 Nov 2026.

- **Length/format**: full papers of 4–6 pages (including tables, figures, references), standard IEEE double-column format.
- **Over-length fee**: papers longer than 6 pages are charged an additional **USD 50 / IDR 500,000 per page** (stated as a registration-fee-table line item, not just a soft limit). **This paper is currently 7 pages** (supervisor-directed expansion, 19 Nov 2026) — confirm with the supervisor whether the extra-page fee is accepted before submitting to EDAS.
- **Template**: Word template at `bit.ly/template-isiber` (A4); PowerPoint template at `bit.ly/isiberfile`. No LaTeX template is offered.
- **Submission platform**: EDAS, `https://edas.info/N35778`.
- **Scope**: Communication/Networking & Broadcasting; Computing & Processing; Robotics & IoT; Signal Processing & Analysis; Information System; Intelligent Business Consulting.
- **Originality/review**: all submissions are checked for originality (high-similarity papers may be rejected); each paper gets 3 reviewers, decided on average score + comments; accepted papers must be revised per reviewer comments.
- **Publication**: IEEE Xplore, but only papers that are both accepted *and presented* at the conference are included — accepted-but-not-presented papers are excluded. PDF compatibility check via ieee-pdf-express.org, Conference ID **68248X**.
- **Registration**: must be completed after acceptance and before the final-manuscript upload.
- **Dates on the site**: submission deadline 28 Feb 2027; acceptance notification 3 Apr 2027; registration payment due 30 Apr 2027; final manuscript upload 3 May 2027; presentation file upload 3 Jun 2027.
- **Date inconsistency on the official page itself** (not a transcription error on our side): the "About" section states the conference is "held in Jakarta, Indonesia, on 25 February 2027," while the page header and the Important Dates table both say **3 July 2027**. The early-bird registration fee deadline (30 Nov 2026) is also 3 months before the stated paper deadline, which the site does not explain. Confirm the real conference date and the active EDAS settings with the organizers before relying on either date.

## Revision scope

The paper retains the on-premises evaluation only. AKS data are excluded. The shortened version retains the 1–32 UE load sweep, the host-control pilot, measured mTLS coverage limits, and the separate eight-UE SCTP delayed-SACK A–B–A intervention. The 35 references in the prior manuscript are retained and the OpenAirInterface/Juju study is added as reference [8]. The author order is Deandro Najwan Ahmad Syahbanna first and Ruki Harwahyu second. Ruki's address is listed as `Corresponding email: ruki.h@ui.ac.id`; Dean's email is removed.

The copy of the IEEE template supplied by ISIBER uses strict OOXML. It was opened and converted through LibreOffice before editing. The DOCX was rendered and visually checked at five A4 pages, within the stated page limit. Review the document in Microsoft Word and validate the final PDF with IEEE PDF eXpress (conference ID 68248X, as listed on the site) before uploading to EDAS. This package has not been submitted to EDAS.

## Presentation revision (14 Nov 2026)

The prior draft was methodologically complete but under-presented next to other ISIBER submissions: no explicit contribution statement, a single figure, and results paragraphs that opened with caveats before the finding. This revision keeps every number, every citation, and every hedge/limitation from the prior draft — nothing was removed or added to the underlying evidence — and restructures presentation only:

- Abstract and Conclusion reordered to lead with the headline numbers (3.29× proxy-CPU growth, the 147.5→49.5 ms delayed-SACK result) before the scope caveats, instead of after.
- Added an explicit three-bullet "contributions" list to the Introduction (paraphrases of claims already in the body; no new claims).
- Split the dense Related Work citation-list paragraph into three shorter thematic paragraphs. Every citation number [1]–[36] is unchanged and still resolves one-to-one against the reference list.
- Added two new figures: Fig. 1, a mesh-scope diagram (which NFs sit inside the Istio PERMISSIVE mesh vs. outside it, and the PassthroughCluster caveat) placed in the testbed section; and Fig. 3, a proxy-CPU-vs-UE-count chart next to the paragraph that already reported those numbers in Table II. The pre-existing load-sweep chart is renumbered Fig. 2.
- Added one short "practical implication" paragraph for operators (checking transport-layer timers like SCTP delayed SACK before attributing a latency tail to mTLS) before the Conclusion — an interpretation of existing numbers, not a new result.
- Results paragraphs reordered sentence-by-sentence so each opens with the finding and number, then states the caveat, instead of caveat-first.

Page count moved from four to five pages, still within the 4–6 page limit. AKS exclusion and all prior limitations (partial mTLS coverage, non-randomized A–B–A order, pcap snap length, separate 32-UE session) are unchanged.

A separate, pre-existing template bug was also fixed: the `Normal` paragraph style (used by nearly all body prose) carried `jc="center"`, so almost every running paragraph rendered center-aligned instead of justified. Fixed by setting `Normal` to justified (`jc="both"`) and adding an explicit `jc="center"` override to the `Heading1`/`Heading5` styles so the numbered section headings and "References" stay centered as intended. Title/author/affiliation block, table/figure captions, and table headers already had their own correct alignment and were not touched.

## Reference cleanup and figure polish (14 Nov 2026)

Two follow-up fixes after a second look:

- **Reference list trimmed 36 → 25.** The Related Work section had grown citation-stacking sentences (`[19]–[25]`, `[26]–[30]`, etc. — up to seven references bundled into one clause). ISIBER does not set a minimum or target reference count; that density came from padding, not a requirement. Removed 11 references that were only ever cited as part of a stacked range and were tangential or redundant with another kept source (e.g. a second zero-trust SLR duplicating [19]→now[16]; a post-quantum-TLS and an industrial-IoT zero-trust paper outside this paper's scope; three M.Sc./Ph.D. theses on multi-cloud cost modeling and CI/CD not connected to this paper's measurements; a Ph.D. dissertation ([30]) that duplicated work by the same author already cited as [10]). The remaining 25 are renumbered [1]–[25] sequentially; every citation was verified to still resolve one-to-one against the reference list (no orphans, nothing cited without an entry). The worst remaining stack is now 4 references in one clause, down from 7.
- **Fig. 1 redrawn in black and white.** The mesh-scope diagram originally used blue/tan fills, which read as inconsistent with a print-oriented IEEE paper. Redrawn with black strokes/text and two grayscale tones (light vs. medium gray) to distinguish the in-mesh and out-of-mesh zones without relying on color, and enlarged slightly (3.3 in → 3.45 in wide) for legibility. Fig. 2 (the pre-existing load-sweep chart) and Fig. 3 (the proxy-CPU chart) are data plots, not architecture diagrams, and were left in color, consistent with normal IEEE practice for line charts.

Still five pages, within the 4–6 page limit.

## Length expansion to 7 pages (19 Nov 2026)

Per the supervisor's direction ("pasin 7 halaman... diperpanjang bukan dengan menambah scope, tapi menambah penjelasan/details aja"), the manuscript was expanded from 5 to 7 pages by adding explanatory depth to the *existing* on-premises scope — no new experiments, numbers, or claims. All added prose reuses facts already established in this paper or the thesis (`naskah/bab3-metodologi.md`) and reuses existing citations rather than adding new ones (reference count stays at 25).

Working file for this round was a further copy the author had paraphrased/re-saved through Word (`isiber_2027_paper_Deandro.docx` in Downloads), not the project copy directly — both are now back in sync.

- **New paragraph, required by the supervisor**: a "the rest of the paper is organized as follows" paragraph at the end of Section I, summarizing Sections II–VI.
- **Added explanatory depth, one paragraph each, in**: Introduction (why operators adopt service mesh — reuses [4],[21],[22]), Related Work (engages the OpenAirInterface/Juju and zero-trust-review citation clusters instead of just listing them), Testbed (the PassthroughCluster/PERMISSIVE mechanism explained mechanically; the AMF dual-role port-exclusion detail; the UERANSIM timestamp instrumentation; the single-node topology rationale; the subscriber/slice configuration; why these specific host services were paused), Results (a worked numeric example for CV/R95; how the mTLS coverage percentage is actually computed; a binomial-confidence-interval caveat on the zero-failure load-sweep result; the throughput check read as a negative result supporting the Fig. 1 scope boundary), and Discussion (the SCTP delayed-SACK mechanism explained from first principles, reusing [23]–[25]; an explicit generalizability/external-validity caveat; an operational takeaway from the host-pilot variance reduction). Conclusion gained one closing sentence.
- **Verified**: citation integrity re-checked after the expansion (`[1]`–`[25]`, all cited, no orphans); one Related-Work paragraph that the editing script had placed before its own context sentence instead of after was caught and reordered.
- **Unrelated defect found and fixed while in the file**: the paraphrase/Word-save round trip had corrupted font sizing on scattered words inside captions and table footnotes — some runs lost their inherited small (`8pt`) size and rendered at body size, reading as a different, heavier font at a glance. Normalized by backfilling the paragraph's own size onto any run missing one (150 runs fixed), not by guessing a single document-wide size.

Still within ISIBER's stated 4–6 page limit *is no longer true* — 7 pages exceeds it. This is a direct, explicit instruction from the supervisor; flag it with them before submission in case the venue enforces the limit strictly or charges an over-length fee.
