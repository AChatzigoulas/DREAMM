# Changelog

## v1.1.2 — 23 December 2026

- Increase ProtDCal descriptor-table and merged-output limits from 8 MiB to 64 MiB in Python and the Java helper. Keep unrelated input limits, descriptor definitions, ordering and rounding unchanged.
- Show surface-depth calculation alongside ProtDCal while both branches are active, then show only the remaining stage. Scientific execution and resource policies are unchanged.
- Improve the researcher-facing installation and results guides, including prerequisites, scientific examples and result interpretation.

## v1.1.1 — 16 December 2026

- Correct conformation–pocket memberships in ranked-site CSV/XLSX and the corresponding JSON display field, preserving distinct-frame counts and numerical summaries.
- Run the existing batched pocket filter and the complete legacy clustering procedure once per analysis; retain scalar comparisons and fit-order checks in tests.
- Retry failed or interrupted Julia package installation using the existing depot, preserving previous diagnostics and dependency-lock checks.
- Clarify ExProSE seed scope, distribution prerequisites, hardware/storage guidance and the current publication process.

## v1.1

- One Linux installer and a configured `dreamm` command for all five input/workflow modes. Basic installs M1/M2; full adds M3–M5.
- Supported PDB and mmCIF input, including protein coordinates from AlphaFold 2 and AlphaFold 3 ModelCIF. Automatic PDB acquisition, selected or all chains, modified-residue conversion and chain-aware residue mapping.
- Modern Python 3.14 and Java 21 runtimes with verified dependency downloads. Reuse of the exact UniClust30 2018_08 database; both accepted official MSMS 2.6.1 archives retain identical executable bytes.
- Original trained classifier, scaling, 727 feature columns and postprocessing retained. ProtDCal uses its original JAR for 470 descriptors and DREAMM's equivalent 29-descriptor wCLQ calculation; independent descriptor and feature branches run concurrently.
- P2Rank 2.5.1 ensemble pocket analysis, ESSA, Conservation, clustering and ranked-site exports. ExProSE generates 1–50 additional conformations, with the reference also analyzed. Normal M5 setup does not require Chimera.
- General residue/charge correspondence fixes, selected alternate-conformation support and shared preparation settings consistent with the accepted legacy controls.
- Complete scientific ZIP downloads and portable PyMOL scripts, including structures and per-conformation outputs.
- Public Classic web interface, sandboxed Mol* 3D visualization, job recovery, secure downloads and administrative reporting. The standalone command does not require a webserver.
- Updated user manual and narrated video tutorial.

P2Rank 2.5.1 and stochastic ExProSE sampling can produce different pockets from historical examples. The preserved membrane classifier is a separate calculation. See [usage and interpretation](USAGE.md).

## v1.0

Original public DREAMM implementation and scientific attribution, preserved under the existing [v1.0 tag](https://github.com/AChatzigoulas/DREAMM/tree/v1.0).
