# ISIBER 2027 paper package

## Files

- `isiber_2027_paper.docx` — manuscript prepared in the A4 IEEE Word template linked from the official ISIBER site.
- `isiber_2027_paper.pdf` — five-page PDF preview rendered from the DOCX with LibreOffice. It has not been run through IEEE PDF eXpress.
- `load_sweep.png` — source chart for Fig. 2 (run-level median attach latency), embedded in the manuscript.
- `fig_mesh_scope.svg` — source diagram for Fig. 1 (service-mesh scope on the testbed), embedded in the manuscript as a rasterized PNG.
- `fig_proxy_cpu.svg` — source chart for Fig. 3 (aggregate proxy CPU by UE count), embedded in the manuscript as a rasterized PNG.

## Venue requirements checked

The ISIBER page currently describes the 2nd ISIBER 2027 and requests full papers of 4–6 pages, including figures, tables, and references, in standard IEEE double-column format. It links the A4 Microsoft Word template and EDAS submission page. The page lists 28 February 2027 as the paper deadline, 3 April 2027 for acceptance notification, 3 May 2027 for the final manuscript, and 3 July 2027 as the conference day. It also states that submissions undergo originality checks and peer review, and that accepted papers must be presented and pass IEEE Xplore quality requirements.

The official page has an inconsistent event date: its About section says 25 February 2027, while its hero and Important Dates sections state 3 July 2027. Confirm dates and the active EDAS submission settings with the organizers before submission.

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
