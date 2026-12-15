# DREAMM web application v1

The public tree contains one front controller, local frontend assets and a pinned Mol* renderer. Private code separates validation, session capabilities, queue transport, publication reading and views. See the [compatibility inventory](COMPATIBILITY.md) and [frontend security notes](SECURITY.md).

## Classic and Modern presentations

Classic is the default presentation. Its green header, blue buttons, dark footer
and checkbox-based submission arrangement follow the original DREAMM interface.
Unchecked shows reference prediction (M1/M2); checked shows ensemble pocket
analysis (M3/M4/M5). Both presentations use the same submission form partial,
validation, queue, status/result templates, downloads and sandboxed Mol* viewer.
No legacy execution PHP, JSmol, jQuery or Bootstrap runtime is restored.

The public Classic interface is [https://dreamm.ni4os.eu/](https://dreamm.ni4os.eu/).
Modern is retained for explicitly authenticated development access through
`?ui=modern`; it is not part of public navigation.
Classic contains no development links or presentation-switching controls.
Ordinary URLs, form submissions, recovery and redirects always remain Classic.
Modern requires explicit `ui=modern` on the request; its own links/forms carry
that choice. It never sets a shared session preference, so a development tab
cannot change a Classic tab. Job capabilities and recovery keys are shared
without changing presentation or authorization.
Modern is available only in local preview or when Apache supplies an
authenticated `REMOTE_USER`; an ordinary client header cannot enable it.
Without that private access, Classic is used and explicit Modern requests fail
with 403. Classic is public. Modern and administrative routes retain Apache authentication.

Run `php -n web/v1/tests/presentation_policy_test.php` for the private-access
guard. `tests/test_presentations.py` extends the existing isolated HTTP tests for
both views, including mmCIF handoff, unique form identities and tab isolation.
The retained Firefox suite explicitly selects Modern for its layout selectors.

## Local preview on Windows

From the repository root, use a local PHP CLI with PDO SQLite. The [official PHP 8.3.36 Windows build](https://www.php.net/downloads.php?os=windows&version=8.3) used for validation was checked against the published SHA-256 `1a097d52b7a68622cdc723073b61cc70caf79c941218ff65b2d8441dbc6b10d4` and unpacked under the ignored local staging tree.

```powershell
python -B web/v1/tests/stage_preview.py web/v1/.local/data
$env:DREAMM_PREVIEW = '1'
$env:DREAMM_WEB_DATA = (Resolve-Path web/v1/.local/data).Path
$ext = (Resolve-Path web/v1/.local/php83/ext).Path
& web/v1/.local/php83/php.exe -n -d "extension_dir=$ext" -d extension=pdo_sqlite -d upload_max_filesize=100000000 -d post_max_size=101048576 -d memory_limit=256M -S 127.0.0.1:8088 -t web/v1/public web/v1/public/index.php
```

Open `http://127.0.0.1:8088/`. Choose any mode and use **Explore frozen example** for results. M5 offers 1RLW, 3RUK and O95425-2. M3 and M4 use the retained 2KS4 result. A normal preview submission validates and queues the input in a dedicated local SQLite file. It stays queued until a worker exists. The preview database, sessions, uploads, runtime and fixture copies are local and ignored by Git. The preview backend rejects non-loopback requests.

Run the HTTP suite with `python -B web/v1/tests/http_test.py web/v1/.local/php83/php.exe`. Run the authenticated Firefox suite with `python -B web/v1/tests/browser_test.py web/v1/.local/php83/php.exe "C:\Program Files\Mozilla Firefox\firefox.exe"`. Add `--fallback` to verify the WebGL-disabled view. These tests use disposable profiles and data directories, bind only loopback, and stop their servers on exit. Run `tests/coordinator_socket_test.py` with a Linux PHP CLI to exercise AF_UNIX against a fake coordinator. The local Windows PHP build does not expose the Unix stream transport.

## Rocky integration

Use a maintained Rocky PHP stream such as the [Rocky 9 PHP 8.3 AppStream](https://docs.rockylinux.org/latest/es/releases/release_notes/9_6/), with `httpd`, `mod_ssl`, `php-fpm`, `php-cli` and `php-common` providing sessions, JSON and the standard stream API. Confirm availability and support on the actual VM. PDO SQLite is required for preview only. The application targets PHP 8.2+ language features. Use Apache `mod_proxy`, `mod_proxy_fcgi`, `mod_ssl`, `mod_dir` and `mod_headers`. Use the version-controlled [production configuration and operations guide](../../deploy/rocky/README.md). Local examples require adaptation to the installation. Bind a dedicated FPM pool socket and keep SELinux enforcing. Set `DREAMM_UPLOAD_MODELS` to the coordinator’s admitted model envelope. Apply deployment-side request rate, disk/retention and FPM admission limits. Mount published artifacts read-only for PHP. Keep PHP session and upload directories private, with upload handoff scoped to the coordinator. Verify Unix peer credentials, path ownership and configured limits in staging.

`CoordinatorQueue` uses newline-delimited JSON over a private Unix socket. It never writes the live SQLite file directly. The [Rocky deployment](../../deploy/rocky/README.md) supplies the versioned coordinator, isolated worker and publication adapters for this contract. Its native scientific qualification and public-exposure status are recorded separately there. The older prototype is retained as historical integration evidence. The two transport operations are:

| Operation | Request data | Response data |
| --- | --- | --- |
| `submit` | `spec`, 256-bit `capability`, idempotent `request`; spec contains a mode and ID/chains/count or private upload ID, SHA-256 and observed model count | `id` (32 lowercase hex), or `error: conflict` for same key with different input |
| `status` | `id`, `capability` | `job` with matching ID, mode, state and optional authoritative timestamps, stage, warnings, failure and FIFO position. On success, include a private publication nonce. Return `error: not_found` for unauthorized or missing jobs |

Both directions carry `schema: dreamm-web-queue/1`. Coordinator admission must independently revalidate upload bytes/hash, chain identity, input structure formats, model completeness and scientific limits. ID modes acquire and validate mmCIF inside the controlled backend. Direct uploads accept PDB and mmCIF (.pdb, .cif and .mmcif). The private upload retains its detected format and exact bytes. PHP performs bounded text/format preflight; the existing standalone source reader validates all atom-site identities and models inside the isolated worker before scientific calculations. The server renders a result only for the authenticated current successful publication. The worker/broker must publish an immutable `published/<job>/<publication>/manifest.json` and its files together. The manifest uses `dreamm-web-result/1`, a summary and keyed artifacts containing `name`, `role`, `label`, `bytes` and `sha256`. Include original files even when a derived browser table is also provided. See the staged sample manifests for concrete fields. Keep protected exports read-only and enforce quotas and retention outside requests. The recovery key is a bearer credential. Exclude request bodies from web tracing and configure session retention and authorized job retention explicitly.

## Uploads and queue status

Both upload workflows accept `.pdb`, `.cif` and `.mmcif` up to the existing
100 MB (100,000,000-byte) file limit. Apache/PHP allow 101,048,576 bytes per
request, including multipart overhead. M2 classifies the first model; M4 analyzes all supplied
models, including a single-model structure. The original source is retained
without renaming its format or rewriting coordinates. CIF syntax, complete
atom-site fields, numeric values and model identities are checked with the
installed lossless reader inside the same isolated scientific job. PHP does not
implement another CIF grammar. A parser rejection is a failed input validation,
not an empty scientific prediction. The existing 10 MB per-frame browser viewer
limit is separate and unchanged; full scientific files remain downloadable.

Active job-status pages automatically open results only after an authorized poll
reports success and the complete published artifact inventory is available.
Failed/cancelled jobs stop polling and remain on the status page. Completed
status pages retain manual result links and the private recovery key. Checking
publication readiness uses file metadata rather than repeatedly hashing archives;
download integrity verification remains unchanged.

The current standalone ensemble tools require an unambiguous fixed-width PDB
projection: for example, author chain IDs and insertion codes must fit that
projection. Unsupported identities are reported explicitly by the scientific
reader/projection; accepting a CIF extension does not imply support for arbitrary
CIF data or molecular topology. Mol* receives the exact verified prepared or
P2Rank predictor PDB frames, with explicit source-to-prepared mappings, while the
original mmCIF remains in the scientific evidence.

Queued jobs report whether execution is administratively disabled, waiting for
both worker slots, awaiting safe shared RAM/swap or storage headroom, or ready for the next check.
The administrator can enable private scientific admission independently of public
HTTP/HTTPS exposure. See the [deployment record](../../deploy/rocky/README.md).

## Scientific visualization

The local [Mol* v5.13.0 release](https://github.com/molstar/molstar/releases/tag/v5.13.0) is pinned by registry signature, archive integrity and bundle hashes in `config/molstar-lock.json`. It loads complete single-frame PDBs and verifies rendered atom serials. The default cartoon displays predicted membrane-penetrating residues as contrasting sticks. Users can rotate, pan, zoom, reset, inspect residue labels, select predicted residues in the table, and enable a molecular surface or atomic detail. Selecting a ranked site opens an occurrence if the current frame lacks one. Later frame changes preserve the selected site, clear an individually selected residue, and remove pocket/interface layers when the site is absent. The single-structure view hides conformation and pocket controls that do not apply.

Results put the structure and predicted-residue table first. Ensemble views additionally show conformation counts, ranked sites and published pocket/ESSA/Conservation tables. Method/profile metadata is available through the authorized **Analysis documentation** download and the unchanged scientific exports. Table counts include all published rows even when the preview is limited to 150.

Renderer startup allows 90 seconds and individual renders 60 seconds. A loading or rendering error offers **Retry 3D viewer**, without cancelling a slow load after 15 seconds or permanently latching a fallback. Only a WebGL initialization failure displays the explicitly labelled, verified 2D Cα projection. Result tables and protected exports remain available independently of WebGL. First-party asset URLs include their content fingerprint to avoid mixing cached parent and renderer implementations after an update.

Publish an optional `viewer-map` artifact with role `viewer-map` and schema `dreamm-viewer/1`. Each ordered frame uses a contiguous `frame-00` through `frame-50` artifact ID, an index, predictor filename, full SHA-256 and atomic count. The frame includes membrane residue identities and their exact atom serials, plus P2Rank pockets with published serials, scores and associated reference residue UIDs. Ranked-site records link to the original frame and pocket identities and carry observed frame counts. The preview builder demonstrates the adapter against frozen evidence. Use the **exact P2Rank input bytes** for ensemble frame artifacts. An aligned or prepared export with a different fingerprint cannot be substituted. Publications without a viewer map still render scientific tables and downloads.

Rocky serves the frontend over HTTPS for browser SHA-256. Classic is public; explicit Modern requests and administration retain Apache password protection. The [Apache include](../../deploy/rocky/apache-application.conf) gives only the two SRI-pinned renderer scripts anonymous CORS and compression. They load without cached credentials or third-party cookies. Result, viewer-map, structure and attachment responses remain session-authorized without CORS grants. The parent CSP, opaque renderer sandbox and private session storage remain enforced.

Historical unauthenticated bookmarks do not authorize new jobs. The manual, video, datasets and compound references use fixed legacy URLs and require separately staged approved files under `resources/`, with the same manifest format. The scientific worker, predictor, queue and checkpoint code remain outside this application tree.


Classic usability: membrane-table checkboxes control all, one, several or no
predicted-residue highlights in cartoon and atomic detail. Residue-number clicks
still focus the structure; ensemble controls retain the verified frame/pocket
mapping. Failed jobs provide sanitized guidance, support email and a copyable ID.
Original upload filenames are bounded display metadata returned only after job
authorization and escaped in headings/titles; old jobs without that metadata use
a generic label. Scientific inputs and stored file paths are unchanged.

The Resources page opens the manual and compound-reference PDFs in a new tab and uses native HTML video
controls. Approved public PDF/video routes deliver inline byte ranges;
private scientific downloads remain attachments. Administrators can replace
these files using [stage_resource.py](../../deploy/rocky/stage_resource.py), which
updates the existing hash-verified resource manifest without application edits.
