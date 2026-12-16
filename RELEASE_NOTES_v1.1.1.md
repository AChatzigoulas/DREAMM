# DREAMM v1.1.1

This patch corrects ensemble membership reporting and installer recovery without changing the membrane classifier, scientific parameters, clustering methodology or site ranking rules.

- Ranked-site CSV/XLSX and JSON display fields list actual unique conformation–pocket pairs. Multiple pockets in one frame no longer produce an averaged, potentially nonexistent pocket identifier. Distinct-frame counts and numerical statistics are preserved.
- Normal ensemble execution uses the existing batched pocket filter and the first complete legacy clustering result once. Scalar/batched comparisons and fit-order regression tests remain available outside scientific execution. The comparison-only JSON field is `null` because a second clustering comparison is no longer performed.
- Full installation retries failed/interrupted Julia package instantiation using its existing depot and retains earlier diagnostic files. Dependency-lock changes remain errors.
- The [usage guide](https://github.com/AChatzigoulas/DREAMM/blob/v1.1.1/USAGE.md) explains that an ExProSE seed does not seed KMeans. The [README](https://github.com/AChatzigoulas/DREAMM/blob/v1.1.1/README.md) includes hardware/storage guidance and links to the latest stable release. The curated source ZIP requires the original scientific assets; the CLI zipapp requires an installed runtime and database.

Install from a full Git checkout using `./install.sh`; see [INSTALL.md](https://github.com/AChatzigoulas/DREAMM/blob/v1.1.1/INSTALL.md) for the separately obtained MSMS archive, exact UniClust30 database and supported platforms. The approved v1.1 manual and video remain applicable and are provided unchanged.

[Webserver](https://dreamm.ni4os.eu/) · [User manual](https://dreamm.ni4os.eu/manual.pdf) · [Video tutorial](https://dreamm.ni4os.eu/DREAMM_subbed.mp4)

Please cite both DREAMM publications:

- Chatzigoulas A. and Cournia Z. Predicting protein-membrane interfaces of peripheral membrane proteins using ensemble machine learning. *Brief Bioinform.* 2022;23(2):bbab518. https://doi.org/10.1093/bib/bbab518
- Chatzigoulas A. and Cournia Z. DREAMM: A web-based server for drugging protein-membrane interfaces as a novel workflow for targeted drug design. *Bioinformatics.* 2022;38(24):5449–5451. https://doi.org/10.1093/bioinformatics/btac680

Existing [third-party notices](https://github.com/AChatzigoulas/DREAMM/blob/v1.1.1/THIRD_PARTY_NOTICES.md) remain unchanged. Support: [achatzig@bioacademy.gr](mailto:achatzig@bioacademy.gr).
