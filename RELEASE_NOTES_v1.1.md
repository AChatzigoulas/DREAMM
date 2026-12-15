# DREAMM v1.1

DREAMM predicts membrane-penetrating residues and optionally characterizes putative ligand-binding pockets near the predicted interface across protein conformations.

## Highlights

- Install the standalone application with `./install.sh`; run `dreamm run -i 1RLW -c A`. Basic supports M1/M2, while full supports M1–M5.
- Use a PDB accession or a supported local PDB/mmCIF structure as appropriate for the mode. Select one or more author chains, or analyze all supported protein chains together. AlphaFold protein models are accepted in supported PDB/ModelCIF layouts.
- The original classifier, scaling, 727 ordered features, 167 zero-filled columns, residue conversions and scientific thresholds are preserved. The validated ProtDCal 470 + 29 implementation and concurrent feature calculation reduce repeated work.
- Ensemble workflows analyze supplied conformations or 1–50 additional ExProSE conformations plus the reference, using P2Rank 2.5.1, ESSA, Conservation and ranked interface sites. P2Rank model updates and stochastic sampling can change pocket results; ExProSE is distance geometry, not molecular dynamics.
- Complete scientific ZIPs include the corresponding structures, tables, evidence and portable PyMOL visualizations. A completed empty prediction is distinguished from a failed calculation.
- The public Classic webserver includes interactive Mol* visualization, residue selection, frame/pocket navigation, job recovery and 100 MB structure uploads.

## Installation and scope

Linux x86-64 is required. Existing installation evidence covers Ubuntu 22.04 under WSL2 and the Rocky Linux 9.9 production environment, subject to the [platform-specific prerequisites](INSTALL.md#tested-platforms). MSMS and the exact UniClust30 database are external prerequisites. Third-party eligibility and redistribution conditions still apply; see [notices](THIRD_PARTY_NOTICES.md).

The scientific assessment primarily concerns peripheral membrane proteins. Input acceptance does not establish predictive accuracy for every protein class. See [usage](USAGE.md) and the [changelog](CHANGELOG.md).

[Webserver](https://dreamm.ni4os.eu/) · [User manual](https://dreamm.ni4os.eu/manual.pdf) · [Video tutorial](https://dreamm.ni4os.eu/DREAMM_subbed.mp4)

Please cite both [DREAMM publications](README.md#cite-dreamm). Support: [achatzig@bioacademy.gr](mailto:achatzig@bioacademy.gr).
