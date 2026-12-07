# DREAMM web compatibility inventory

Historical evidence is the retained `app.tar.gz` under `var/www/html/dreamm/`, read as bounded text and metadata. No legacy web files were executed or installed during that audit. Its detailed source audit remains in the private project evidence, outside this checkout. See the current [scientific usage guide](../../USAGE.md) and [deployment record](../../deploy/rocky/README.md).

| Legacy mode and POST | Actual branches and outputs | New workflow |
| --- | --- | --- |
| M1 `upload.php`, `pdb_code`, `chains` | PDB ID, whole protein or comma/space-separated chain selection. Extract then `waiting.php` launches classifier. | Fetch and validate source in backend, classify model 0 once. |
| M2 `upload2.php`, `fileToUpload` | PDB, 10,000,000-byte handler limit, no chain UI. Original uploaded bytes can contain multiple models. The classifier uses model 0. | Keep original bytes and report source model count. No uploaded-chain field. |
| M3 `upload3.php`, `nmr`, `chains` | PDB ID with optional chains, first-model classifier then uploaded-style ensemble worker. Legacy raw-PDB dependency did not reliably match ID ingestion. | Worker resolves full-model mmCIF and confirms the ensemble. Analyze all supplied models. |
| M4 `upload4.php`, `fileToUpload2` | PDB upload and ensemble analysis. Legacy size check referred to the wrong field. One-model PDB is valid. | Same byte bound as M2, balanced PDB models, no uploaded-chain field. |
| M5 `upload5.php`, `exprose`, `chains`, `nconfs` | PDB ID, optional chains, documented 1–50. Legacy count was ambiguous. Generation and subsequent pocket analysis use different settings and artifacts. | Explicit 1–50 additional count and total including model 0. Show fixed approved method settings. Runtime admission remains separate from input validation. |

Rocky staging now executes all five modes through the installed standalone CLI;
see the [deployment record](../../deploy/rocky/README.md). Native acceptance used
M5 with two additional conformations. Earlier standalone evidence covers singleton
generation; this does not establish a fresh Rocky test of every admitted count.

Root PHP inventory (18): `index.php` and byte-identical `index-old.php`; five `upload*.php`; three `queued*.php`; three `waiting*.php`; `busy.php`; `downloads.php`, `downloads2.php`, `download_results.php`, `download_datasets.php`. No authenticated session was used. `time.txt`, second-resolution labels, `pdb_code`, `chains`, `time`, `nconfs` and raw predictor `outpt` carried queue/result state. M1/M2 prediction on GET was a side effect. M3–M5 used the ensemble result page, despite nearly identical JSmol page code. The downloader preferred ZIP over CSV and ran unrelated cleanup. New GETs are read-only. Legacy POST field adapters require the new session and CSRF token. Old result identifiers and raw result query strings confer no access. New job IDs on legacy result URLs redirect through the protected job route.

Presentation dependencies were Bootstrap, jQuery, jQuery Easing, local scrolling navigation CSS/JS, JSmol 14.31.2, prepared PDBs and JSmol commands built from query text. Root HTML was search-engine verification. The bundled JSmol PHP relay, vendor examples, and ProtDCal API HTML are third-party surfaces, not DREAMM workflows. They stay out of the new document root. Preserve approved manual, example video, compound PDF and dataset ZIP via explicitly staged fixed resources. Preserve PDB/PML/CSV/XLSX/ZIP bytes through manifests. Render reference calls, per-frame pockets, cluster/site tables, occurrence, ESSA, Conservation and warnings from worker data, with no new scoring or numbering policy.

The replacement Mol* panel uses the manifest-bound predictor frame, stable reference residue IDs and published P2Rank atom serials. It never interprets the old `outpt` query as a viewer command. Atom detail, ranked-site links and absent-frame states replace ad hoc legacy highlighting. A missing or mismatched mapping leaves scientific tables and protected original exports usable. The retained 2KS4 and 1RLW examples include their original ZIPs. Local 3RUK and O95425-2 previews expose verified retained artifacts individually because their original ZIPs were not present in the retained result directories.
