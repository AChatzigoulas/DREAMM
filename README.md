# DREAMM v1.1.2

DREAMM (Drugging pRotein mEmbrAne Machine learning Method) predicts membrane-penetrating amino acid residues from protein structures. It also identifies and characterizes putative ligand-binding pockets near the predicted protein–membrane interface across conformations.

Use the **[DREAMM webserver](https://dreamm.ni4os.eu/)** to submit structures, explore predictions in an interactive molecular viewer and download results. Install the **standalone Linux application** to run analyses locally.

[User manual](https://dreamm.ni4os.eu/manual.pdf) · [Video tutorial](https://dreamm.ni4os.eu/DREAMM_subbed.mp4) · [Latest stable release](https://github.com/AChatzigoulas/DREAMM/releases/latest)

## Choose a workflow

| Mode | Input | Analysis |
| --- | --- | --- |
| **M1** | PDB ID or local structure | Predict membrane-penetrating residues in the first model. |
| **M2** | Local structure | The same residue prediction, using an uploaded or local file. |
| **M3** | PDB ID or local structure | Predict interface pockets in the supplied conformations, including single-model structures. |
| **M4** | Local structure or ensemble | The same pocket analysis, using your own conformations. |
| **M5** | PDB ID or local structure | Generate 1–50 additional ExProSE conformations and analyze them together with the reference. |

Local input accepts PDB and mmCIF files, including protein structures from AlphaFold 2 and AlphaFold 3. The standalone command accepts local files in every mode; the webserver provides file uploads through M2 and M4.

For M3–M5, membrane residues are predicted once on the first, reference conformation. P2Rank predicts pockets in each conformation. Pockets with a minimum surface-atom distance **< 5 Å** from predicted membrane residues are grouped into ranked binding sites. ExProSE generates conformations by distance geometry, rather than molecular dynamics.

See the [input and results guide](USAGE.md) for all five commands, chain selection and interpretation.

## Install

Choose **Basic** for M1/M2 residue prediction, or **Full** for all five modes. Full includes pocket analysis, spreadsheet exports and ExProSE.

Before starting, obtain the separately licensed **MSMS 2.6.1 Linux archive** and choose a location for **UniClust30 2018_08**. The installer can reuse the database or download it for you. Follow the [Linux installation guide](INSTALL.md) for prerequisites and these two steps.

```sh
git clone --branch v1.1.2 https://github.com/AChatzigoulas/DREAMM.git
cd DREAMM
./install.sh
export PATH="$HOME/.local/bin:$PATH"

dreamm run -i 1RLW -c A
```

The installer asks whether to install Basic or Full and where to find MSMS and the database. It installs and configures the scientific software automatically. The prediction command prints the results directory.

Use the Git commands above for installation. The downloadable source ZIP does not include all required scientific files; see [alternative installation options](INSTALL.md#source-zip-and-cli-downloads). The `.pyz` command-line program requires the scientific software and database to be installed first.

## Hardware and storage

| Item | What you need |
| --- | --- |
| Operating system | 64-bit (x86-64) Linux. Tested environments: Ubuntu 22.04 under WSL2 and Rocky Linux 9.9. See [platform prerequisites](INSTALL.md#tested-platforms). |
| Memory and CPUs | Tested with 16 GiB RAM and 16 CPU threads. These are not fixed minimum requirements; memory needs depend on protein size and the number of conformations. HHblits uses 15 threads for the Conservation search. |
| UniClust30 database | **86.38 GiB** installed. A fresh download and extraction require at least **124 GiB free**, including space for the compressed archive and extraction. |
| Application and analyses | Allow **6 GiB free** for a new installation, plus working space for analyses and results. An SSD is recommended for the database. |

An existing database is used in place without a second copy. See [disk-space requirements](INSTALL.md#disk-space) before allocating storage.

## Scientific scope

DREAMM uses a majority vote of five machine-learning estimators and 727 features. It was developed and evaluated primarily for **peripheral membrane proteins**. Before interpreting predictions, check structural confidence, especially for AlphaFold models. The [results guide](USAGE.md#interpret-the-predictions) explains residue eligibility, terminal/gap flags, pocket ranking, Conservation and ESSA.

## Cite DREAMM

Please cite both publications:

- Chatzigoulas A. and Cournia Z. **Predicting protein-membrane interfaces of peripheral membrane proteins using ensemble machine learning.** *Briefings in Bioinformatics*. 2022;23(2):bbab518. [doi:10.1093/bib/bbab518](https://doi.org/10.1093/bib/bbab518)
- Chatzigoulas A. and Cournia Z. **DREAMM: A web-based server for drugging protein-membrane interfaces as a novel workflow for targeted drug design.** *Bioinformatics*. 2022;38(24):5449–5451. [doi:10.1093/bioinformatics/btac680](https://doi.org/10.1093/bioinformatics/btac680)

## Help and project information

For help, [open an issue](https://github.com/AChatzigoulas/DREAMM/issues) or email [achatzig@bioacademy.gr](mailto:achatzig@bioacademy.gr). Include your DREAMM version, command and error message, or the Job ID for a web submission. Share a structure only if you are permitted to do so; keep recovery keys private.

DREAMM is distributed under [GPL-3.0](LICENSE). Scientific dependencies have their own [licences and usage conditions](THIRD_PARTY_NOTICES.md).

[Release notes](RELEASE_NOTES_v1.1.2.md) · [Changelog](CHANGELOG.md) · [Developer and server documentation](DEVELOPERS.md)
