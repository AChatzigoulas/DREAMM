# DREAMM v1.1.2

This patch supports larger descriptor tables and makes concurrent progress reporting accurate. The classifier, scientific methods, dependency versions and resource policies are unchanged.

- ProtDCal descriptor tables and merged outputs can be up to 64 MiB, replacing the former 8 MiB limit in Python and the rebuilt Java helper. Other input limits and integrity checks are preserved. A production M2 prediction on a 3,230-residue AlphaFold complex completed successfully after this correction.
- During residue/Cα depth calculation, the webserver shows “Feature extraction — Surface depth calculation” alongside “ProtDCal — Descriptor calculation” while both branches are active. It shows only the remaining stage when either finishes.
- The installation and results guides now focus on the steps and scientific information researchers need.

Install from a full Git checkout using `./install.sh`; see [INSTALL.md](https://github.com/AChatzigoulas/DREAMM/blob/v1.1.2/INSTALL.md) for prerequisites, the separately obtained MSMS archive and the exact UniClust30 database. See [USAGE.md](https://github.com/AChatzigoulas/DREAMM/blob/v1.1.2/USAGE.md) for M1–M5 commands and interpretation. The curated source ZIP requires the original scientific assets; the CLI zipapp requires an installed runtime and database. The approved manual and tutorial are provided unchanged.

[Webserver](https://dreamm.ni4os.eu/) · [User manual](https://dreamm.ni4os.eu/manual.pdf) · [Video tutorial](https://dreamm.ni4os.eu/DREAMM_subbed.mp4)

Please cite both DREAMM publications:

- Chatzigoulas A. and Cournia Z. Predicting protein-membrane interfaces of peripheral membrane proteins using ensemble machine learning. *Brief Bioinform.* 2022;23(2):bbab518. https://doi.org/10.1093/bib/bbab518
- Chatzigoulas A. and Cournia Z. DREAMM: A web-based server for drugging protein-membrane interfaces as a novel workflow for targeted drug design. *Bioinformatics.* 2022;38(24):5449–5451. https://doi.org/10.1093/bioinformatics/btac680

Existing [third-party notices](https://github.com/AChatzigoulas/DREAMM/blob/v1.1.2/THIRD_PARTY_NOTICES.md) and recorded licensing uncertainties remain unchanged. Support: [achatzig@bioacademy.gr](mailto:achatzig@bioacademy.gr).
