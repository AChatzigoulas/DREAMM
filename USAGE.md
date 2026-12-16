# DREAMM inputs and results

This guide describes standalone Linux commands and their scientific outputs. For the webserver's forms, job recovery and Mol* viewer, use the [user manual](https://dreamm.ni4os.eu/manual.pdf) or [video tutorial](https://dreamm.ni4os.eu/DREAMM_subbed.mp4).

## Choose a workflow

Basic installations support **M1/M2 residue prediction**. Full also supports **M3–M5 interface-pocket analysis**.

| Mode | Example | Purpose |
| --- | --- | --- |
| **M1** | `dreamm run -i 1RLW -c A` | Retrieve a PDB entry and predict membrane-penetrating residues. Local files are also accepted. |
| **M2** | `dreamm run --mode M2 -i protein.pdb` | Predict residues from a local structure. |
| **M3** | `dreamm run --mode M3 -i 2KS4` | Analyze pockets in the models of a PDB entry. Local files and single-model structures are also accepted. |
| **M4** | `dreamm run --mode M4 -i ensemble.cif` | Analyze pockets in your own structure or conformational ensemble. |
| **M5** | `dreamm run --mode M5 -i 1RLW -c A --additional 2` | Generate two additional ExProSE conformations and analyze them with the reference, giving three conformations. |

Replace example filenames with your own files. To try M2 with the included structure, run `dreamm run --mode M2 -i examples/1rlw/source.pdb` from the checkout. Use `dreamm run --help` for all options.

## Prepare your input

### Structures and chains

Local input accepts **PDB** (`.pdb`, `.ent`) and **mmCIF** (`.cif`, `.mmcif`). M1, M3 and M5 can also retrieve a four-character PDB ID from RCSB. This retrieves the deposited entry; provide a local structure if you need a particular assembly or edited model.

Select author chains with `-c A`, `-c A B` or `-c A,B`. Omitting `-c` analyzes all supported protein chains together, preserving their interactions. Quote paths containing spaces:

```sh
dreamm run --mode M2 -i "my structures/protein.cif" -c A B
```

Use protein coordinates with correct atom elements, residue names, chain IDs and numbering. Preparation is performed at pH 7.0. Structures containing unsupported chemistry or identifiers that the scientific tools cannot represent may require preparation before submission.

### Reference conformation and ensembles

M1/M2 use the **first model**. M3–M5 also predict membrane residues on that first, reference conformation, then analyze pockets across the conformations. Choose a reference representing the membrane-interacting state where possible.

For M3/M4, supply conformations in one multi-model PDB or mmCIF file. Experimental ensembles and conformations from molecular simulations can be used. Keep the same selected chains, residue identities and numbering across models. In PDB format, enclose each model in `MODEL` and `ENDMDL` records. A single-model structure is also accepted.

For M5, `--additional N` requests **1–50 generated conformations in addition to the reference**. ExProSE uses distance geometry with tolerance weighting factor 0.4, rather than molecular dynamics. M5 does not accept insertion codes in the reference; use M3/M4 to analyze supplied conformations of such structures.

### AlphaFold structures

AlphaFold 2 PDB/mmCIF and supported AlphaFold 3 ModelCIF protein structures can be used as local input. Use M2 for a reference prediction or M4 for compatible supplied conformations.

Before interpreting predictions, check structural confidence, especially near the proposed membrane interface. Low-confidence regions can affect exposure, residue contacts and pocket geometry. DREAMM does not remove them automatically. If preparing a confidence-filtered model, keep retained residue numbers and coordinates unchanged and consider the effect of new chain ends. The [manual](https://dreamm.ni4os.eu/manual.pdf) includes a practical example.

## Find the outputs

The command prints a new `DREAMM-<accession-or-mode>-<suffix>/` directory in your current directory. Choose another location with `--output` and a new directory name:

```sh
dreamm run -i 1RLW -c A --output results-1RLW
```

The paths below are relative to that directory. A top-level `complete.json` marks success. Failed or interrupted analyses may leave partial files; their presence alone does not indicate completion.

### M1/M2: membrane residues

Start with **`exports/membrane.csv`**, or extract **`exports/DREAMM-results.zip`** for the complete results.

| File in the ZIP | Contents |
| --- | --- |
| `membrane.csv` | Final predicted residues and terminal/gap flags. |
| `structure.pdb` | Prepared protein used for prediction. |
| `view.pml` | PyMOL visualization of the structure and predictions. |
| `README.txt` | Archive instructions. |
| `evidence/` | Calculated features, raw predictions, scaling data and residue correspondence files for detailed analysis. |

The residue table contains:

| Column | Meaning |
| --- | --- |
| `chain` | Protein chain ID. |
| `resnum` | Residue number, including an insertion suffix where supported. |
| `Amino acid` | One-letter amino acid code. |
| `broken_chain` | Terminal/gap flag: **1** marks a prediction within three residue-number positions of a chain end or numbering gap; **0** means no flag. The prediction remains retained. |

Inspect flagged positions because a missing neighboring segment can affect their exposure.

### M3–M5: pockets and binding sites

Extract **`attempt/results/DREAMM-ensemble.zip`**. Start with **`default/results.txt`** and **`default/binding-sites.xlsx`** or **`.csv`**. With `--ensemble-profile alphafold`, use the corresponding `alphafold/` folder instead of `default/`.

| File or directory in the ZIP | Contents |
| --- | --- |
| `reference-membrane.csv` | Reference predictions, with the same columns as `membrane.csv`. |
| `reference-membrane-and-conservation.json` | Reference predictions and per-residue Conservation. |
| `original-source.pdb` or `original-source.cif` | Submitted or retrieved structure. |
| `structures/source-frames/` | Ordered source conformations. |
| `structures/prepared/`, `structures/aligned/` | Prepared and aligned structures used for pocket prediction. |
| `default/results.txt` | Readable ranked-site summary. |
| `default/binding-sites.csv`, `.xlsx` | Ranked sites and summary statistics. |
| `default/interface-pockets.csv`, `.xlsx` | Individual membrane-residue/pocket associations. |
| `default/profile-result.json` | Detailed site results and exact frame/pocket memberships. |
| `default/frame-##.pdb_predictions.csv` | All P2Rank pockets in a conformation, with scores, centers, assigned residues and surface atoms. |
| `default/frame-##.pdb_residues.csv` | P2Rank residue scores and pocket assignments. |
| `default/essa/` | Per-residue ESSA for conformations with interface pockets. |
| `default/visualizations/` | PyMOL scripts and structure/pocket data. |

The reference is **`frame-00`**. In M5, `frame-01` onward are generated conformations. Raw P2Rank atom IDs refer to the corresponding **aligned** structure.

M5 also provides files under `generation/native/`:

| File or directory | Contents |
| --- | --- |
| `input.pdb` | Generation input. |
| `pdbs/out.pdb.1`, `out.pdb.2`, … | Generated structures. |
| `rmsds.tsv` | RMSD of each generated structure from the input. |
| `rmsfs.tsv`, `rmsfs.png` | Residue fluctuations; rows follow `input.pdb` residue order. |
| `spe_scores.tsv` | Stochastic proximity embedding error for each generated structure. |
| `pcs/` | Available PCA projections and plots. |
| `pymol/` | Principal-component scripts. From `generation/native/`, open the input with a script, for example `pymol input.pdb pymol/view_pc_1.pml`. |

PCA outputs are provided where defined for the generated ensemble.

### Open the PyMOL visualizations

Extract the archive, then choose **File → Run Script** in PyMOL. Open **`view.pml`** for M1/M2, or **`default/visualizations/frame-##.pdb.pml`** for an ensemble frame (use `alphafold/` if selected).

The scripts load the structure and highlight predicted residues; ensemble scripts also display interface pockets. They work from any working directory, including paths with spaces on Windows, Linux and macOS. No DREAMM installation or extra PyMOL plugin is needed to open them. Use **File → Save Session As** to save a `.pse` session.

## Interpret the predictions

### Membrane-penetrating residues

DREAMM calculates DSSP secondary structure, FreeSASA solvent accessibility, MSMS depth, Wimley–White hydrophobicity, PDB2PQR atomic charges, HHblits sequence Conservation, Cα neighborhoods within 7 Å, ProDy fluctuations and ProtDCal descriptors.

Residues with **mean residue depth < 2.5 Å** are eligible. A majority vote of five estimators uses **727 features** to assign each eligible residue a raw label. A positive label is a candidate. The spatial filter retains positive residues in the group A, R, N, D, C, E, Q, G, H, S and K only when their centers of mass are **< 14 Å** from a positive residue outside that group. Negative-numbered residues are excluded from final predictions. `membrane.csv` lists the final calls after filtering.

A completed analysis may predict no membrane-penetrating residues. If no residues meet the classification eligibility criterion, DREAMM reports an analysis error instead.

### Interface pockets and ranked sites

P2Rank 2.5.1 predicts pockets in each conformation. Interface association requires a **minimum surface-atom distance < 5 Å** between the pocket's assigned protein surface atoms and a predicted membrane residue. A pocket associated with several residues appears in several rows of `interface-pockets.csv`.

| Association column | Meaning |
| --- | --- |
| `residue`, `conformation` | Associated membrane residue and frame. |
| `site_rank`, `score` | P2Rank pocket rank within that conformation and its score. |
| `dist_surf` | Minimum residue-to-pocket surface-atom distance, in Å. |
| `dist_center` | Minimum distance from a membrane-residue atom to the pocket center, in Å. |
| `res_id`, `surf_atoms` | P2Rank-assigned protein residues and surface atom IDs. |
| `center_x`, `center_y`, `center_z` | Pocket center coordinates, in Å. |
| `conservation`, `ESSA`, `class` | Pocket Conservation, ESSA and cluster assignment. |

DREAMM clusters pockets at similar positions across conformations. It uses KMeans with silhouette-based cluster-count selection when a conformation contributes multiple retained pockets, or MeanShift when each contributes at most one. Sites are ranked by their **highest P2Rank score**.

CSV and XLSX ranked-site tables contain the same data:

| Site column | Meaning |
| --- | --- |
| First column | Binding-site label, corresponding to `results.txt`. |
| `conformation_#_pocket_#` | Actual conformation–pocket memberships. For example, `frame-01.pdb_pocket_4` is pocket 4 in frame-01. Multiple pockets in one frame are listed separately. |
| `total_conformations` | Distinct conformations containing the site. Each counts once; the analyzed set includes the reference. |
| `membrane-penetrating_residues` | Associated predicted membrane residues. |
| `highest_score`, `highest_score_conf` | Highest P2Rank score and its conformation. |
| `dist_surf_mean`, `dist_surf_std` | Mean and standard deviation of the shortest surface-association distance in each contributing frame, in Å. |
| `dist_center_mean`, `dist_center_std` | Corresponding statistics for the shortest residue-to-pocket center distance. |
| `site_rank_mean`, `site_rank_std` | P2Rank rank statistics across contributing frames. |
| `center_x_mean`, `center_y_mean`, `center_z_mean` and corresponding `_std` columns | Mean pocket center coordinates and their standard deviations, in Å. |
| `conservation_mean`, `conservation_std` | Site Conservation statistics. Each pocket value averages Conservation over its assigned residues. |
| `ESSA_mean`, `ESSA_std` | Site ESSA statistics. Each pocket value is the median ESSA of its assigned residues. Higher ESSA z-scores indicate greater relative effects of local perturbations on modeled global motions. |

Statistics summarize the conformations containing the site. Zero standard deviation for a single contributing frame does not demonstrate a lack of structural variability. Use `profile-result.json` for exact pocket and conformation memberships.

No qualifying interface pockets produces a completed analysis with empty site tables and a zero-site summary.

### Scientific interpretation

Assess predictions alongside protein function, structure quality, accessibility and experimental evidence. DREAMM was developed primarily for peripheral membrane proteins; accepting another protein type does not establish predictive accuracy for that class.

P2Rank scores describe predicted pockets, Conservation describes sequence conservation, and ESSA describes sensitivity of modeled motions. Recurrence describes the analyzed conformations. These measures do not establish ligand affinity, experimental druggability or equilibrium occupancy. DREAMM does not predict membrane orientation or lipid-specific affinity.

## Longer analyses and repeat runs

The default overall timeout is **five hours**, with separate stage deadlines. For longer analyses, set `--timeout SECONDS` and increase the relevant stage deadline with `--stage-timeout STAGE=SECONDS`. Each must fit within the overall timeout. For example:

```sh
dreamm run -i 1RLW -c A --timeout 86400 --stage-timeout hhblits=86400
```

`--processes N` limits CPU affinity; HHblits still requests 15 threads. See `dreamm run --help` for optional local memory and storage limits.

M5 `--seed NUMBER` sets the ExProSE random seed. It **does not seed KMeans**: assignments and site summaries can vary even for the same supplied or reused ensemble. Fresh HHblits searches can also produce differences in Conservation.

Completed reference predictions and generated conformations can be reused through advanced options. See `dreamm export-reference --help`, `dreamm export-generation --help` and `dreamm run --help` when needed.

## Troubleshooting

| Problem | Action |
| --- | --- |
| PDB ID is rejected | Enter the four-character accession using an English keyboard. Similar-looking characters are not transliterated. |
| Structure cannot be read or prepared | Check the format, atom elements, residue/chain IDs and model records. Keep the original when making a corrected copy. M5 cannot use insertion codes; use M3/M4 for supplied ensembles. |
| Time limit reached | Increase the overall and affected stage deadlines, allowing enough memory and working space. |
| No residues or sites | Check that the analysis completed. A completed empty result means no final predictions or no pockets meeting the interface criterion. |
| PyMOL shows no structure | Extract the archive and open its current `view.pml` or per-frame `.pml` using “File → Run Script”. |
| Scientific dependencies cannot be found | Check the installation and Basic/Full bundle. See [installation troubleshooting](INSTALL.md#troubleshooting). |

Web uploads are limited to **100 MB** and hosted results are retained for **seven days**. Save the private recovery key and download results before expiry. These server limits and expiry do not apply to local standalone results.

For help, email [achatzig@bioacademy.gr](mailto:achatzig@bioacademy.gr) with the version, command and error, or the Job ID for a web submission. Share structures only if permitted; keep recovery keys private. Please [cite both DREAMM publications](README.md#cite-dreamm) when using the results.
