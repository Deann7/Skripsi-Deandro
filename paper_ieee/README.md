# IEEE conference paper for Overleaf

The complete two-column manuscript is in main.tex. It has one author, Deandro Najwan Ahmad Syahbanna. All diagrams and plots are drawn in LaTeX, so no image upload or external data file is needed.

To use it, create a blank project in Overleaf, upload main.tex, set the compiler to **pdfLaTeX**, and compile. Alternatively, upload the ZIP in this directory as a new project. The source uses the standard IEEEtran conference class and common Overleaf packages.

The manuscript is in English to match the supplied IEEE conference template. It covers the initial on-premises/AKS comparison, the on-premises UE load sweep, diagnostic latency analysis, and the host-control pilot. It includes procedure-specific results, run-level confidence intervals, separate NF and sidecar resource data, security-coverage counts, and host-control phase results. Its 30 references are all cited, including every source in the thesis bibliography. The 32-UE point is explicitly identified as a separate session. The paper does not claim that the mesh overhead is solely cryptographic mTLS overhead, that PERMISSIVE encrypts all SBI traffic, or that the cause of the latency spike has been proven.

The separate reviewer_assessment.md records strengths, publication risks, and changes made during the internal review. It is not part of the Overleaf upload.

The included preview PDF has **8 pages** in IEEE two-column format. It was compiled locally with Tectonic/XeTeX as a layout check, with no overfull-box warnings. Overleaf's pdfLaTeX may paginate slightly differently; check the final page count and PDF in Overleaf before submission.

The source uses the IEEE **conference** class supplied for this project. If a specific IEEE journal is chosen, obtain that journal's required template and page/word rules and adapt the source before submitting; a Scopus quartile is a property of a particular indexed journal, not of this LaTeX template. Acceptance and indexing cannot be inferred from the format alone.
