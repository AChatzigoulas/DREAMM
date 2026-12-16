# DREAMM v1.1.1 developer guide

| Original source | Standalone source | Responsibility |
| --- | --- | --- |
| [`extract_features.py`](https://github.com/AChatzigoulas/DREAMM/blob/481055593c5676fb8f2a29c13e776782d772e527/dreamm/ML/extract_features.py) | [Acquisition and configured CLI](src/dreamm/configured.py), [intake](src/dreamm/cli.py), [mmCIF](src/dreamm_m1/mmcif_input.py) and [PDB](src/dreamm_m1/pdb_input.py) readers | Stage and fingerprint the original structure, retain all input models and select the first for prediction. |
| `featurizer` filter, mutation and preparation | [Historical conversions](src/dreamm/legacy_residues.py), [MoleculeKit filter](src/dreamm/modern.py), [two preparation passes](src/dreamm/modern_preparation.py) and [correspondence](src/dreamm/residue_mapping.py) | Apply the original table to selected polymer residues, retain N/CA/C/O during mutation and carry original IDs into the prepared structures and charges. |
| `featurizer` structural, sequence and neighbourhood features | [Pipeline](src/dreamm/modern_pipeline.py), [native tool calls](src/dreamm_m1/native_m1.py), [feature assembly](src/dreamm_m1/extraction.py), [Conservation](src/dreamm/trusted_science.py) | Preserve DSSP order, fixed HHblits search, FreeSASA/MSMS, ProDy, MDAnalysis and the original residue-number reduction for neighbourhood counts. |
| [`train_ProtDCal.py`](https://github.com/AChatzigoulas/DREAMM/blob/481055593c5676fb8f2a29c13e776782d772e527/dreamm/ML/train_ProtDCal.py) | [Adapter and identity join](src/dreamm_m1/identity.py), [470-column JVM integration](src/dreamm_m1/protdcal.py), [29-column wCLQ kernel](src/dreamm_m1/wclq.py), [Java finish helper](java/src/org/dreamm/m1/WclqFinish.java) | Run ProtDCal 4.5 with its original descriptor definitions, restore original precision and merge exactly 499 descriptor columns. |
| [Public `predict.py`](https://github.com/AChatzigoulas/DREAMM/blob/481055593c5676fb8f2a29c13e776782d772e527/dreamm/ML/predict.py) and retained web `all-res_testing.py` | [Inference](src/dreamm/modern_inference.py), [model loader](src/dreamm/model_compat.py), [legacy feature order](src/dreamm_m1/features.py) and [postprocessing](src/dreamm_m1/inference.py) | Verify the pinned model and reference, assemble 727 columns including 167 zeros, scale, infer and emit membrane calls with chain-local terminal/gap flags. |
| Web ensemble preparation, P2Rank and site analysis | [Reference checkpoint](src/dreamm/reference_export.py), [ensemble intake](src/dreamm/ensemble_source.py), [alignment and P2Rank](src/dreamm/ensemble_run.py), [filtering, ESSA and ranking](src/dreamm/ensemble_analysis.py) | Infer the reference once, followed by model-specific preparation and prediction, strict `<5 Å` interface association and versioned analysis. Frozen P2Rank artifacts retain their own model/profile provenance. |
| Web Chimera, DSSP and ExProSE branch | [Polar preparation](src/dreamm/polar.py), [generation](src/dreamm/generation.py) and [Julia entry](src/dreamm/data/exprose_entry.jl) | Use the qualified runtime and `-w 0.4` to generate the requested additional conformations. Preserve all generated coordinates. Mark undefined optional PCA output appropriately. |
| Job scripting and result delivery | [Local reference run](src/dreamm/trusted.py), [process groups](src/dreamm/process.py), [bounded-worker supervisor](src/dreamm/local.py), [coordinator client](src/dreamm/coordinator.py) and [exports](src/dreamm/exports.py) | Bind evidence to one attempt. Verify child exit and artifacts before completion. Emit PDB, CSV, PML and ZIP for single structures and ranked-site, XLSX and structural exports for ensembles. |

## Standalone and server paths

Ordinary `dreamm run -i` reads the installed configuration, acquires or reads coordinates, and runs a scientific process group for each reference or ensemble phase. It supports selected or all protein chains, with optional local resource preferences. Local memory and scratch checks use sampling. Standalone qualification applies to trusted local input.

The retained [bounded supervisor](src/dreamm/local.py), [isolated entry point](src/dreamm/local_entry.py), [scientific admission](src/dreamm/worker.py), [coordinator client](src/dreamm/coordinator.py) and [submission receipts](src/dreamm/jobs.py) are separate integration components. The explicit bounded-worker CLI route requires the frozen M1 1RLW case, delegated cgroups, supported bubblewrap, and its original fixed resource admission. The coordinator client also rejects M5 singleton submissions, although standalone M5 accepts `--additional 1`. They are not the current production scheduler. The deployed [Rocky coordinator and worker](deploy/rocky/README.md) use the installed standalone runtime in systemd isolation, with native M1–M5 acceptance recorded separately.

## Scientific safeguards and evidence

- Preserve the [tool locks](runtime/) and [scientific source pins](core-sources.json). Fields such as `scientific_release_qualified: false` on acquisition/build manifests describe that operation's scope. Some are required by the installer. Artifact verification and scientific qualification are recorded separately.
- The archived 8 MiB source/artifact and 20-model defaults remain in bounded intake and inspection. The configured CLI's local budget replaces those defaults. This does not remove fixed-width PDB projections, the 9,999-model parser ceiling, or downstream stage-specific bounds such as the 8 MiB wCLQ and P2Rank table checks. M5 has its own range of 1–50 additional frames.
- [Preparation](src/dreamm/modern_preparation.py) sets `guess_bonds=False` in the shared M1–M5 settings. This skips the modern detector's fallback full-graph guessing, which the legacy preparation did not perform; it retains explicit nonstandard-bond detection (`detect_specs=None`), PDB2PQR templates, peptide connectivity, protonation and distance-based disulfide recognition. Native comparisons preserve the four controls and two 2KS4 frames; see the [deployment evidence](deploy/rocky/README.md#shared-preparation-policy). Detector dataclasses and atom/residue identifiers are serialized into complete JSON receipt fields without changing the native objects used by preparation.
- [Ensemble preparation](src/dreamm/ensemble_run.py) retains the hash-pinned archived 1RLW mmCIF bridge where applicable. M5 carries available explicit reference bonds by author atom identity and protects reference-verified terminal hydrogen aliases from a newer geometric renaming heuristic. These general M5 adapters replace the former 1RLW-only bond-guessing exception; they do not alter generated coordinates or ExProSE.
- [Writer normalization](src/dreamm/writer_identity.py) preserves reviewed 1RLW bytes and removes permitted MoleculeKit-generated segment labels when the source had a blank segment field. Source identities, projection receipts and atom correspondence allow verification. Separate [prepared-structure adapters](src/dreamm/modern_preparation.py) handle qualified fixture-specific header and segment layouts.
- The [M5 polar preparation](src/dreamm/polar.py) uses a pinned chemical-component dictionary, terminal templates and explicit bond records. It rejects unresolved topology. For a controlled comparison or fallback, install with a lawfully obtained `--chimera-installer` on a fresh full prefix and select `dreamm run --mode M5 … --chimera`. Current runtime setup does not add that fallback to an already finalized full runtime in place.
- The [ranked site aggregation](src/dreamm/ensemble_analysis.py) groups by frame and cluster before ordering sites by maximum P2Rank score. The legacy CSV/XLSX display field `conformation_#_pocket_#` uses the integer conversion of the mean pocket rank per frame/site. When several pockets in a frame share a cluster, use the `pockets` and `frames` lists in `profile-result.json` for exact memberships.

## Installer requirements and evidence

| User-visible behavior | Where to verify it |
| --- | --- |
| Host Python, architecture, non-root ownership, required tools, interactive defaults, upgrade and launcher paths | [Installer](tools/install.py), [shell entry point](install.sh) |
| Acquisition from versioned sources, archive cache reuse, native builds and historical Git objects | [Download selection](tools/acquire_runtime.py), [ProDy build](tools/build_prody.py), [FreeSASA, JDK helper and pinned assets](tools/install_trusted.py), [vendor MSMS archive identity](runtime/trusted-native.json) |
| UniClust30 bytes and symbolic links, free-space reserve, download resume and verification in place | [Database lock](runtime/uniclust30-2018_08.json), [acquisition](tools/acquire_database.py), [verification receipt](src/dreamm/database_receipt.py) |
| Full-profile additions, private Julia depot and graphics libraries | [P2Rank installer](tools/install_p2rank.py), [export dependencies](tools/install_ensemble_extras.py), [Julia extraction](tools/install_generation.py), [package instantiation](tools/qualify_generation.py), [Julia manifest](runtime/julia/Manifest.toml) |
| Supported input forms, default output directories, reference reuse and mode-specific exports | [Configured execution](src/dreamm/configured.py), [membrane exports](src/dreamm/exports.py), [ensemble execution](src/dreamm/ensemble_local.py), [site tables](src/dreamm/ensemble_analysis.py) |

## Standalone validation

On Ubuntu 22.04 under WSL2, qualification used a fresh non-root basic prefix and upgraded it to full. The scientific controls include M1/M2 reference predictions, a two-chain M2 input with duplicate residue numbers and insertion B:11A, the 20-frame 2KS4 M3/M4 ensemble, a single-model M4 and 1RLW M5 analyses with two and three total frames. Some integrations reused verified reference or stage outputs. Platform and method qualification applies to the cases exercised.

The Rocky Linux 9.9 Full installation and native M1–M5 executions were also completed, including a fresh HHblits search, classifier/call/flag comparisons and authorized result retrieval. The bzip2 SONAME compatibility prerequisite is documented in [INSTALL.md](INSTALL.md#tested-platforms). Subsequent focused fixes cover charge/residue correspondence, selected alternate conformations, ModelCIF identities and complete exports. This is retained evidence, not a new scientific run for release packaging.

In a focused 1RLW M2 check, a fresh HHblits search on the verified database on ext4 and recomputed Conservation gave the same 95 eligible raw labels and all seven final calls and flags, with the other features reused. Conservation differed at 122 of 126 query positions (maximum absolute difference 0.00451). Preserve those distinctions when reporting repeatability.


## Repository and distribution layout

`src/`, `java/`, `runtime/`, `tools/`, `tests/` and `examples/` contain the standalone application, its dependencies' identities, installers and tests. `web/v1/` and `deploy/rocky/` are separately deployed server components; the standalone installer does not configure Apache, PHP, systemd or the public queue.

The legacy `dreamm/` and `data/` trees and all existing Git history remain intact. Some scientific assets are read from their original historical commit. Do not remove historical Git objects or use a shallow clone for installation. The public example is 1RLW; private job records and retained research evidence are not release assets. Some frontend replay tests need a separately held evidence workspace and are not an install prerequisite.

`python3 tools/build_release.py --output dist/DREAMM-v1.1.1-source.zip` packages only tracked files in the curated source areas, including the web source and Mol* notice. `python3 build.py --output dist/DREAMM-v1.1.1.pyz` builds the matching CLI. Both commands refuse to overwrite an existing artifact. The source archive includes per-file `SHA256SUMS`; publish a second checksum file for the release assets. Keep the corresponding source available whenever distributing the zipapp.

## Publication procedure

DREAMM [v1.1](https://github.com/AChatzigoulas/DREAMM/releases/tag/v1.1) was published at `1eb029614a6164debe4d8616ca66fa0f3781511f`. Preserve that release and annotated tag. Version 1.1.1 is prepared locally and requires separate owner approval before any deployment, merge, push, tag or publication. Existing [third-party notices](THIRD_PARTY_NOTICES.md) and recorded uncertainties remain applicable.

After approval, use a clean Linux publication clone, including a native Linux filesystem under WSL: historical filenames cannot all be checked out by Windows Git. Substitute the reviewed checkout and asset directory below, verify the fetched commit against the approved SHA, and stop on unexpected remote changes:

```sh
git clone https://github.com/AChatzigoulas/DREAMM.git DREAMM-publish
cd DREAMM-publish
git fetch origin --tags
git fetch /path/to/reviewed-checkout codex/release-v1.1.1
git switch -c codex/publish-v1.1.1 FETCH_HEAD
git merge-base --is-ancestor origin/dev codex/publish-v1.1.1
git merge-base --is-ancestor origin/main codex/publish-v1.1.1
git switch dev
git merge --ff-only codex/publish-v1.1.1
git switch main
git merge --ff-only dev
git push --atomic origin dev main
git tag -a v1.1.1 -m "DREAMM v1.1.1"
git push origin v1.1.1
gh release create v1.1.1 /path/to/assets/DREAMM-v1.1.1-source.zip /path/to/assets/DREAMM-v1.1.1.pyz /path/to/assets/DREAMM-v1.1.1-manual.pdf /path/to/assets/DREAMM-v1.1.1-tutorial.mp4 /path/to/assets/SHA256SUMS --verify-tag --draft --title "DREAMM v1.1.1" --notes-file RELEASE_NOTES_v1.1.1.md
# Review the draft, then publish the normal stable release:
gh release edit v1.1.1 --draft=false --latest
```

Verify the approved commit before pushing and the remote `dev`, `main` and tag afterward. Stop if either fast-forward check fails or `v1.1.1` already exists. Never force-push, retag a published version, replace legacy files or rewrite history. Check all public asset downloads against their checksums and verify the latest stable release and documentation links. GitHub's automatic archives carry the full tagged tree and its licensing implications.
