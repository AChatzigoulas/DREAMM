# Rocky production deployment

The standalone scientific baseline is `dev` at
`8199ac3b9379b380150335ccfe6b0da30b8696c7`. Deployment changes belong to the
local `codex/rocky-staging-20261207` branch. The web snapshot originates from
the previously accepted workspace `web/v1`; `web-snapshot.json` records its
original file identities before deployment-specific corrections.

Current owner-administered production endpoint: **https://dreamm.ni4os.eu**;
HTTPS by IP remains available. The 12 December server state is Rocky 9.9,
kernel `5.14.0-741.33.1.el9_9.x86_64`. The owner's domain virtual host,
HTTP redirect with ACME exceptions, renewal of both certificates and Apache
reload hook are captured in `apache-domain.conf`, `apache-acme.conf`,
`dreamm-cert-renew.service` and `certificate-reload-hook.sh`. These snapshots
preserve the live settings; Phase 1 does not reissue certificates, change DNS,
update RPMs or replace firewall/resource policy. `dnf-automatic-download.timer`
remains the owner's download-only update mechanism. Application links and the
viewer origin are derived from the current request, so domain and IP access
retain separate host-scoped sessions and the existing recovery-key mechanism.

The shared mmCIF reader uses label atom/component identities when the respective
author column is absent. Supplied author columns retain precedence and validation;
original bytes, tags and raw fields remain unchanged in source evidence. This
also applies to ModelCIF uploads and ensemble-frame projection.

Phase 1 generalizes wCLQ input parsing to prepared residues with one selected
alternate conformation. Atom duplicates, conflicting alternate states and
missing/duplicate C-alpha identities remain errors; coordinates and occupancies
are not rewritten. The contact graph, 29 weights, original 470-descriptor JAR
and exact Java serialization are unchanged. After preparation/mapping, the
modern pipeline starts the complete descriptor branch on one stdlib executor
thread while independent features execute in the main thread. Both must succeed
before merging/inference. Scientific budgets propagate into the descriptor
thread; a failed branch cancels its sibling's external tool, and each tool keeps
its original deadline and inherited worker containment. No new timing system
or worker-resource policy is introduced.

Phase 2 installs the IP virtual host from `apache-public.conf` as
`/etc/httpd/conf.d/00-dreamm-public.conf`, before `dreamm-domain.conf`. This
makes the IP certificate the default for clients without DNS SNI while the
named host continues to serve the domain certificate. Both trusted HTTPS
origins, HTTP redirection and the ACME exception were checked without issuing
certificates or changing renewal policy.

Classic now provides fixed, sanitized failure explanations with the support
email and copyable Job ID; distinct non-English PDB-ID guidance; predicted
residue checkboxes with Select All / Deselect All; and persistent colors in
atomic detail. New M2/M4 submissions keep a bounded original filename only as
private display metadata (including recovery and tab titles). It is never a
scientific path and does not change submission idempotency. Older jobs whose
original filename was not retained continue to show a generic upload label.
The file called `6OR3.cif` in the Phase 1 case contains **PDB 6OR2 (MmpL3)**;
its accepted 732-residue scientific result was not changed.

The manual and tutorial keep `/manual.pdf` and `/DREAMM_subbed.mp4`, now inline,
with native PDF/video viewing and single byte-range support. Replace approved
assets from an administrative shell without editing PHP or typing checksums:

```bash
sudo python3 /opt/dreamm/deploy/rocky/stage_resource.py manual /path/new-manual.pdf
sudo python3 /opt/dreamm/deploy/rocky/stage_resource.py video /path/new-tutorial.mp4
sudo restorecon -R /extra/dreamm/web-data/resources
```

The helper streams a versioned file and atomically updates the existing resource
manifest, leaving the previous asset available for administrative rollback.
Scientific ZIPs and private job artifacts retain their authorization and attachment
behavior. No scientific runtime, worker budget, retention or analytics changes
are part of Phase 2.

## Administration (Phase 3)

`/admin/jobs` and `/admin/system` require the existing Apache administration
password. PHP also requires Apache's `REMOTE_USER`; neither page accepts actions
or grants access to another user's result capability. No administrative link or
interface switch is added to the public navigation. PHP does not read the queue
database, scientific directories, system logs or privileged commands directly.
It requests fixed, bounded read-only reports over the existing coordinator socket.
Retained Job IDs open the existing Classic pages in a new tab under
`/admin/jobs/<id>` (or `/results` for completed jobs). This read-only administrator
path keeps authentication on status polling, viewer data and downloads, renders
no recovery key and grants no access to the ordinary user session. Public
`/jobs/<id>` authorization and seven-day expiry remain unchanged.

Jobs reporting supports UTC day/week/month/year/all-time/custom date ranges,
aggregate CSV, daily/monthly charts and paginated retained history. Each queue job
counts once, not once per attempt or idempotent retry. Success rate excludes
cancelled, queued and running jobs. Execution statistics use finished jobs that
started and have complete attempt timing. Initial queue wait is preserved across
recoveries; execution sums recorded attempt intervals, excluding inactive recovery
gaps. Mean and median queue waits exclude unproven historical timings. The private
`job_attempts` rows expire with their seven-day job; only anonymous histograms remain.
Dates refer to submission.
Older deleted history cannot be reconstructed; the dashboard records its coverage.

At the existing seven-day expiry, anonymous counts and second-resolution duration
histograms are transferred into `usage_rollup` in the same SQLite transaction as
the job-row deletion. Inputs, results, filenames, IDs, capabilities and scientific
logs keep their existing retention. No identifiers or raw logs enter long-term
rollups. IP-based unique-submitter analytics remain **disabled**, with no IP hashing,
analytics cookies, local storage or tracking scripts. No approval is implied.

The coordinator refreshes system information every 15 minutes using fixed
read-only commands. Its read-only mount protection remains unchanged: DNF queries
run instead in the existing update-download service's optional `ExecStartPost`,
installed from `dnf-automatic-download-status.conf` as
`/etc/systemd/system/dnf-automatic-download.service.d/dreamm-status.conf`.
This uses cached metadata (`-C`) and atomically saves a root-private package
snapshot to `queue/maintenance.json`. Bootstrap it once with
`sudo python3 -I -B /opt/dreamm/deploy/rocky/administration.py --refresh-packages`.
The dashboard never refreshes repositories, installs packages, changes services
or requests a reboot. Each cache displays its timestamp; missing information is
labelled unavailable. RAM/swap/disk reads are current. The existing update-download
and certificate-renewal timers and download-only policy are unchanged. PHP has no
new privileges, services or filesystem access.

Manual DNF transactions also refresh the same cached snapshot through the native
DNF 4 transaction callback in `dnf_maintenance.py`, installed as
`/usr/lib/python3.9/site-packages/dnf-plugins/dreamm_maintenance.py`. No new package,
service, timer or repository refresh is introduced. This optional hook runs after
DNF releases its RPM transaction lock; status collection failure cannot fail a
successful upgrade. The coordinator reads the newest small snapshot immediately.
A reboot recommendation from an older boot is marked unavailable until refreshed.

Native M2 qualification exposed one remaining namespace assumption in
`src/dreamm/charge_stage.py`. The deployment branch locates the charge packages
from the already verified `charge/bin/python3.14` interpreter instead of
`/runtime`. The PDB2PQR options, serializer capture, preparation passes and
scientific calculations are unchanged. The baseline Git branch and original
installed CLI artifact are preserved; the deployed CLI is rebuilt from this
versioned correction. Namespace and ordinary-prefix path tests cover it.

## Installed host and storage

NEW-VM is `snf-86998.ok-kno.grnetcloud.net`, IPv4 `83.212.81.125`.
Rocky 9.3 was upgraded through official Rocky repositories to 9.9. The updated
kernel `5.14.0-741.29.1.el9_9.x86_64` has booted. SELinux remains enforcing.
The host firewall permits SSH and DHCPv6-client, plus destination-specific IPv4
ports 80/443 at `83.212.81.125`. HTTP serves ACME tokens only; HTTPS serves
password-protected staging. No production DNS was changed.
PHP 8.3.37 comes from Rocky's PHP 8.3 AppStream. Apache and PHP-FPM use their
distribution security updates.

The 120 GiB `/dev/vdb` holds ext4, labelled `dreamm-data`, UUID
`62b9ec22-65a3-48fd-ba03-facb1cc39033`. It is mounted at `/extra` with
`nodev,nosuid`, a 5 GiB root-only filesystem reserve and a UUID-based fstab entry. Persistence
was verified after reboot. The underlying mountpoint has mode 000. Application
units require the mount and test `ConditionPathIsMountPoint=/extra`.

| Location | Purpose |
| --- | --- |
| `/extra/uniclust30_2018_08` | Exact unpacked database; read-only inside workers |
| `/extra/deployment/standalone` | Full checkout of this deployment branch; `dev` remains the approved scientific baseline |
| `/extra/deployment/runtime-v1.1` | Documented Full installation, pinned archives and build receipts |
| `/extra/deployment/scientific.json` | Installer-generated configuration |
| `/opt/dreamm/web/v1` | Root-owned application snapshot |
| `/opt/dreamm/deploy/rocky` | Root-owned queue, worker and publication adapters |
| `/extra/dreamm/queue` | Root-private SQLite queue and lifetime lock |
| `/extra/dreamm/jobs/<id>` | Private attempt inputs, logs, checkpoints and outputs |
| `/extra/dreamm/web-data` | Private PHP sessions/uploads and authenticated publications |
| `/run/dreamm/coordinator.sock` | Root:apache 0660 queue socket, with peer-UID checks |
| `/var/lib/dreamm-deployment` | Administrative receipts and pre-change configuration backups |

## Scientific installation

The database is streamed from OLD-VM through existing locally authenticated SSH
connections. No private key or SSH agent is forwarded. Files resume separately,
are checked against every pinned SHA-256, and are renamed into place only after
verification. The two original relative links are recreated exactly. No archive
or second database copy is staged. Completion is recorded separately under
`/extra/deployment/database-transfer.json`.

The host-local installation unit waits for that verified completion receipt and
then executes the existing installer as `rocky`:

```sh
cd /extra/deployment/standalone
./install.sh --profile full --prefix /extra/deployment/runtime-v1.1 \
  --config /extra/deployment/scientific.json \
  --database /extra/uniclust30_2018_08 \
  --msms-archive /extra/deployment/runtime-v1.1/cache/msms_i86_64Linux2_2.6.1.tar.gz \
  --reuse-downloads /extra/deployment/runtime-v1.1/cache
```

Dependency acquisition and native builds use the established version locks.
No OLD-VM executable or installed environment is copied. Installation and native
scientific acceptance are recorded separately below.

Installed versions are Python 3.14.10, Temurin Java 21.0.13+9 LTS, Julia
1.10.13 and P2Rank 2.5.1. The original ProtDCal 470+29 implementation, vendor
MSMS, MoleculeKit, HH-suite and scientific locks are retained. The current CLI
has SHA-256 `2eeda0ffdffe82f959a98f1a0d3fd56e9fc355a958854ab14f561c83df8a1e9b`.
The preceding full-locator CLI (`9a8da10a5b180761adea2506b73b62b342f4331552a231fea0196f1860786dd4`),
earlier compatibility artifacts and original installation are retained privately.
The current build changes PyMOL presentation exports only. The accepted full
residue mapping, native PDB2PQR transformation accounting and shared
`guess_bonds=False` policy remain unchanged. Classifier, features, scaling, postprocessing,
dependencies and scientific-asset pins are unchanged.
This resource-policy revision changes receipt transport, receipt-aware completion
checks and remaining-stage deadline accounting; it does not change scientific
calculations. Only the receipt helper's first-party source pin changes in
`core-sources.json`; third-party, model, database and feature pins are unchanged.
Runtime manifest
SHA-256 is `063fc6c0b95c98c3492c25e44bf43b18e04cd91f7b74311480ccfec2418ed739`;
generation manifest SHA-256 is
`7cd4fd8e237c64b0731bce8a6099b3f79be28c3573812a045b9849be37e33904`.

Rocky's `bzip2-libs-1.0.8-11.el9.x86_64` uses the `libbz2.so.1` soname, while
the unchanged pinned DSSP 3.0 binary requests `libbz2.so.1.0`. The versioned
[`system_libraries.py`](system_libraries.py) verifies the RPM, upstream version,
required BZ2 symbols and complete DSSP loader resolution before creating the
otherwise absent `/usr/lib64/libbz2.so.1.0 -> libbz2.so.1` compatibility name.
It copies no library and changes no scientific binary or pinned runtime hash.
The exact system-library hash and package identity are retained in
`/var/lib/dreamm-deployment/system-libraries.json`. Recheck this qualification
after system-library updates; do not substitute a different DSSP build.

After the documented installer succeeds, run the root-owned
[`prepare_runtime.py`](prepare_runtime.py) to verify this platform dependency,
seal the shared scientific files, and create the worker-readable deployment
configuration. Ordinary CLI configuration remains private to the installer user.

The database alone occupies 86.38 GiB. Storage remaining after swap and current
qualification is recorded in the private resource-policy receipts. The system
disk retains more than 8 GiB free. On `/extra`, filesystem reserved blocks protect
5 GiB from unprivileged writers; `df`'s available space excludes that reserve.
There is no fixed 8 GiB job-scratch allocation or 20 GiB admission floor. Large
retained jobs can still exhaust this 120 GiB data volume, so apply retention and
add capacity when real job sizes require it.

## M5 preparation compatibility

Read-only inspection of OLD-VM confirmed MoleculeKit 1.3.4's `proteinPrepare`
delegated to `systemPrepare`. Neither that preparation path nor its default
PDB reader guessed a complete bond graph. The legacy non-peptidic-bond helper
inspected existing bonds; the modern `detectNonStandardResidues` prepass was
absent. Original M5 prepared both its reference and generated files separately,
without transferring a reference graph between PDB files.

MoleculeKit 1.17.19 adds that detector and defaults to distance-based guessing
when explicit bonds are absent. An incomplete deposited side chain rebuilt by
M1 can therefore trigger a new guessed crosslink when M5 prepares its already
completed reference again. The verified 5BZZ example failed at **frame 0**:
rebuilt TYR A46 CE1 (C) and ASN A48 HB3 (H) were 1.505745662454318 Å apart.
The deposited/filtered TYR contained only N, CA, C, O and CB, so CE1 did not
exist in the deposited coordinates. This is not evidence of a malformed upload
or an ExProSE-created covalent bond. There is also a short CE1–ASN CB contact
(2.3106165843774242 Å) in the prepared reference; sampling retains local strain
from rebuilt atoms and does not establish experimentally plausible side chains.

The initial 8 December correction set `guess_bonds=False` for M5 ensemble
preparation only. The shared policy below supersedes that scope. Explicit bond
detection remains active, with PDB2PQR's existing residue templates, titration,
disulfide detection and preparation options unchanged. Explicit bonds present
in the filtered reference are copied by unique author chain/residue/insertion/
atom/alternate/element identity into generated frames; missing heavy endpoints,
conflicting bonds and unsupported explicit chemistry fail. Missing hydrogen
endpoints in polar-only generator output are recorded. No reference bonds are
invented from distances by this adapter.
The former 1RLW-only exception is replaced by this versioned M5 policy, recorded
in each `preparation-topology-*.json` receipt.

A second modern helper, absent from MoleculeKit 1.3.4, geometrically renames a
lone N-near hydrogen to `H`. In generated frame 2 it mistook terminal ARG A14
H2 for a lone amide H. PDB2PQR subsequently mapped H1 to `H` as well, creating
duplicate names and `KeyError: 'H'` during hydrogen removal. The M5-only adapter
preserves terminal N-H aliases already established in the complete M1 reference
and named by the pinned PDB2PQR terminal templates. It leaves internal-amide
normalization active and does not change coordinates, titration or force fields.
The helper is restored after each call, including failure; M1 is untouched.
This behavior and every avoided rename are recorded in version 3 topology
receipts. Unsupported explicit chemistry continues to fail.

The recovered 5BZZ chain-A submission completed with all 50 original generated
conformations plus its reference: 51 ordered 314-residue frames. The complete
M1 checkpoint (203 eligible residues, three final calls and all Conservation
values) and all generated-coordinate hashes were reused unchanged. P2Rank
default produced 582 pockets; strict `<5 Å` filtering retained 13 interface
pockets with 14 byte-identical scalar/batched association rows. ESSA completed
for all 13 frames requiring it; clustering/ranking yielded one site near A263
and A264, present in 13/51 frames. This occurrence is not thermodynamic occupancy
or evidence of experimental binding. The rebuilt-sidechain strain described
above remains an input-quality caveat, not a geometry correction claimed here.

All 1,563 scientific-file checksums, 496 ZIP members and 112 published artifacts
verified. The unchanged three M1 calls, complete frame/residue maps, generated
coordinates, CSV/XLSX/PML and structural exports were retained. Authenticated
Mol* checks rendered frame 50, selected the ranked site and its 22 interface
atoms, and preserved the opaque `allow-scripts` sandbox and mobile layout.
The scientific process group and isolated unit exited cleanly. No M1 feature
extraction or generation was repeated during this continuation.

The isolated regression prepared the actual failing reference and one frozen
generated conformation, retained a synthetic explicit disulfide through
`systemPrepare`, rejected an unsupported explicit crosslink, and passed four
focused atom-identity/topology/alias tests. These are preparation checks, not a new validation
of molecular accuracy. Generation settings and coordinates remain unchanged.

An administrator may authorize a failed M5 continuation with a root-owned
`queue/recoveries/<job>.json`, fenced to its prior attempt, run, reference and
completed generation hashes. The coordinator preserves the complete old attempt;
the isolated worker exports and validates the existing generation checkpoint
before using the ordinary CLI. No client-supplied checkpoint paths are accepted.
Shared credential-free runtime configuration is worker-readable (0644); each
job's configuration remains private (0600). A startup-only permission failure
was corrected before any resumed scientific stage ran; its receipt is retained.

## Classic presentation and private development view

The 9 December presentation-only update makes Classic the default, with
`https://83.212.81.125/?ui=classic` and
`https://83.212.81.125/?ui=modern` as explicit entry points. Classic is now public;
Modern and administrative endpoints retain Apache password protection. Private
jobs still require their session capability or recovery key. Only the two pinned
renderer scripts have anonymous CORS; they are compressed and need no cached
Basic credentials. The renderer SDK URL includes its content fingerprint. No
DNS, scientific-runtime, worker-resource or TLS-renewal setting changes.

The subsequent interaction audit removed the Classic development-switch link
and the shared session presentation preference after reproducing both leaks in
a browser. Ordinary routes always render Classic. Only explicit, privately
authorized `ui=modern` requests render Modern; its links, forms and redirects
carry that request choice. A developer tab, browser history or recovery cannot
change the default of another Classic journey. Shared job capabilities remain
unchanged. The long-term interface-consolidation decision is pending owner
review; no redesign or removal of the development view is performed here.

Classic reuses the original green-header/blue-button/dark-footer presentation
and groups the five workflows with a pocket-analysis checkbox. It retains
PDB/mmCIF uploads, the 100,000,000-byte limit, chain selection and 1–50 additional
M5 conformations. A single shared form partial supplies both presentations.
Status/result templates, session capabilities, recovery, idempotency, coordinator,
worker policy, publication and download mechanisms are shared without a second
backend. The same sandboxed Mol* component provides frame/site navigation.
The original executable PHP, timestamp queue, public result paths, JSmol and old
JavaScript libraries are not deployed. The M3 form wording now describes the
already supported deposited-model scope rather than implying NMR-only admission.

Focused PHP 8.3 HTTP checks cover both views: all five modes, PDB/mmCIF handoff,
chains, generation bounds, CSRF, idempotency, recovery, cross-session denial,
publication integrity, queue/failure states and a synthetic empty-display case.
Actual protected HTTPS checks reuse completed M1–M5 and GGGS publications;
download hashes and portable PML contents remain valid. Chrome desktop/mobile
inspection verifies forms, checkbox operation, Mol* structures, first/last frame
navigation, site highlights and presentation isolation on authorized jobs.
Isolated frontend browser states verify queued/running/failed display and active
completion redirection, without inserting test jobs into the live scientific
queue. No scientific calculation or qualification benchmark is repeated.

The 10 December viewer correction addresses a reproduced startup failure:
delaying the pinned SDK for 20 seconds caused the old 15-second timeout to
cancel the iframe load and permanently select the 2D fallback. The parent and
opaque renderer now use a nonce-bound versioned protocol, bounded longer startup,
and an explicit retry. WebGL initialization failure remains a clearly labelled
fallback condition, not normal 3D acceptance. Cartoon, membrane sticks, residue
selection, surface, reset, frame/site navigation and atom correspondence are
checked in real browser interactions using retained scientific results.

The redundant analysis-summary panel is removed. Results emphasize predicted
membrane-penetrating residue counts and the viewer/table pair; only ensemble
views expose ensemble metrics/legends. An authorized documentation download
retains method/profile context. Scientific files and result schemas are unchanged.

Latest acceptance distinguishes local and deployed evidence: PHP 8.3.36 local
checks pass 42 HTTP scenarios across both presentations and lint all 19 PHP
files. Real local Chromium renders frozen 1RLW, 2KS4, 3RUK and O95425-2 atom/site
correspondence, including native camera gestures, residue picking, surface and
the large fixture's A34 warning/4-of-16 occurrence. Delayed-SDK, failed-asset
retry and deliberately disabled-WebGL cases are separate fault tests. Protected
staging passes the new 1RLW complete-atom/cartoon/stick and surface checks.
Rocky PHP 8.3.37 passes the six-exchange fake Unix-socket contract and presentation
policy checks. The broader post-update staging browser sequence was declined
by tool approval before execution; do not treat earlier M2–M5 checks as fresh
acceptance of the updated renderer. That sequence remains pending, alongside
cross-browser and physical-device checks. No scientific jobs were submitted.

An attempted local Firefox headless harness did not produce reliable layout
measurements; this task makes no new Firefox pass claim. Physical mobile/touch
and screen-reader acceptance are separate unverified checks. The main CSP,
opaque sandbox and asset-only credentialed CORS remain unchanged; unsupported
general Mol* file/download, illumination and XR controls are not exposed.
Presentation rollback copies and acceptance
receipts are stored privately under
`/var/lib/dreamm-deployment/classic-presentation-20261209/`. Only PHP-FPM needs
a graceful reload for template/opcache refresh; scientific services are not
restarted. Scientific artifact hashes, resource policy, encrypted swap,
retention, TLS renewal and SELinux remain unchanged.

## Portable PyMOL downloads

On 9 December the original GGGS PML failure was reproduced in PyMOL: a relative
`load structure.pdb` resolved against the application's working directory, and
a semicolon in a comment produced an additional parser error. The common M1/M2
exporter and M3–M5 frame exporter now include losslessly compressed PDB/point
data and load it with `cmd.read_pdbstr` in an ordinary PML Python block.
Only PyMOL's bundled Python standard library is needed. There are no filesystem
or network dependencies, so extracted-directory names and spaces do not affect
loading. Native `embed` commands were not used because some PyMOL releases
restrict them to `.p1m` files. Membrane/pocket selections, hiding and coloring
are scoped to their intended objects, with distinct names for ensemble frames.
ExProSE's existing self-contained PCA pseudoatom drawings are preserved.

Export-only regeneration revised 187 PML files across 21 completed staging
publications covering all five modes. Original scientific archives and previous
publications remain unchanged. Only PML, presentation README and corresponding
ZIP-member checksums change in new downloads; every structure, feature, score,
prediction and other scientific member is byte-identical. Publication pointers
were updated atomically with state/attempt/previous-publication fencing;
authorization, completion timestamps, retention and job states are unchanged.
No scientific stage ran and no PyMOL dependency was installed on the server.

All 13 focused export tests passed under the existing Linux Python 3.14 runtime.
Native Windows PyMOL 2.6.0a0 loaded and rendered 1RLW M1, GGGS M2, first/last
2KS4 M3/M4 frames and empty/positive 1RLW M5 frames from unrelated directories
with spaces. Loaded coordinates exactly matched direct PDB loading, selections
were object-scoped, pocket spheres were present, and unrelated objects remained
untouched. A GGGS PSE saved and reopened with the same structure/highlights.
Native Linux/macOS PyMOL was unavailable; no native pass is claimed there.
The PML uses the same path-independent PyMOL API on those systems.

Re-downloading through the existing authenticated URLs returns the revised
archives. The GGGS PML also loaded when copied alone without `structure.pdb`.
PSE generation is optional in the user's PyMOL (File > Save Session As), avoiding
a new server dependency or session-version coupling in ordinary downloads.

## Full-locator charge correspondence

The 9 December charge-mapping correction preserves the full pre-preparation
locator: chain, author residue number, insertion code and segment. PQR does not
serialize segments. All compatible source locators are considered, including
empty and non-empty segments at the same author position. Resolution requires
one unique locator or explicit native serializer evidence; missing, conflicting
and ambiguous bindings fail. The two segmentless reference C-alpha lookups use
the same resolver. Reviewed fixture-specific writer projections are unchanged.

General reference preparation captures the original PDB2PQR parser atom
identities and its final serializer identities without changing returned data
or options. The version-2 serializer receipt is bound to the exact input hash.
It also observes the existing PROPKA-path `remove_hydrogens()` operation:
removed input hydrogens are listed explicitly, and rebuilt hydrogens retain
their proven source residue without being assigned a fictitious original atom
UID. Every input atom must be retained or have a validated native hydrogen
removal record. Missing heavy atoms, duplicate ancestry, unexplained losses and
cross-residue claims still fail. This is transformation accounting, not an
element-repair policy or a change to hydrogen preparation.

Retained original and element-corrected AAY/GGGS preparations map all 43/45
residues and all 804/802 PQR atoms. Fresh serializer capture reproduces their
PQR bytes exactly, including all charges, radii and coordinates. The original
malformed element fields remain unchanged and chemically invalid; successful
identity mapping does not certify their chemistry. Accepted 1RLW, 8YOQ and
3RUK charge rows replay identically. Real inference on all four frozen feature
controls still matches 2,168 raw labels and 88 final calls/terminal flags.

Both element-corrected files then completed fresh M2 submissions through the
password-protected HTTPS application: AAY job
`2629a166d4742fb936bb35768b8f6de6` classified 42 eligible residues and retained
30 calls; GGGS job `70235a4d47b90c1a20a0cd2af4ee606e` classified 40 and retained
19. Both ran fresh 15-thread HHblits and feature extraction, original-model
inference, postprocessing and fenced publication. All five downloadable
artifacts per job matched their publication hashes, both 89-member scientific
ZIPs passed CRC verification, results and structure/viewer-map routes loaded,
and cross-session downloads were denied. The 27 focused Linux mapping,
compatibility and charge-entry tests passed. These new-input results are
computational predictions, not historical-parity or experimental-validation
claims. The malformed original jobs were preserved without downstream reruns.
The native acceptance artifact has SHA-256
`54bd413038fe703ffbec4a9d3ebbcdd839312c0ae427f113ea07444422a0a3cf`.
That charge-mapping checkpoint's reproducible artifact differs only by LF normalization of
`core-sources.json`; every Python module and scientific data byte is identical.

## Shared preparation policy

On 9 December 2026 the common M1–M5 setting was qualified as
`systemPrepare(..., guess_bonds=False, detect_specs=None)`. The flag controls
only the modern nonstandard-residue detector's fallback full-graph guessing
when input bonds are absent. DREAMM does not consume that guessed graph as a
descriptor, surface, dynamics or classifier input. PDB2PQR's independent
template-based preparation, peptide links, pH 7.0 protonation and disulfide
recognition remain active. This does **not** disable all geometry-based
preparation or bypass detection of declared unsupported chemistry.

| Frozen M1 control | Residues | Matching real raw labels | Matching final calls/flags |
| --- | ---: | ---: | ---: |
| 1RLW | 126 | 95/95 | 7/7 |
| 8YOQ | 367 | 244/244 | 1/1 |
| 3RUK chain A | 464 | 285/285 | 11/11 |
| O95425-2 | 1,788 | 1,544/1,544 | 69/69 |

Native False preparations preserve every atom/residue identity and coordinate
and reproduce each frozen legacy-compatible prepared PDB exactly. Protonation
tables match the accepted True preparations byte-for-byte. The existing
8YOQ/O95425 writer metadata projections are applied to both sides; no new
coordinate projection or numerical tolerance was introduced. The independent
external charge pass is unaffected by this option; its exact accepted PQRs were
reused. All 499 descriptor columns across all 2,745 residue rows and the ordered
727-column feature checkpoints were hash-verified and reused **after** matching
their preparation inputs. Actual scaling and original-model inference were
executed again: 2,168 raw labels and 88 final calls/terminal flags match. Existing
accepted machine-precision scaling differences remain; no new searches,
descriptor extraction, training or full M1 run was performed.

The 46-residue crambin structure 1CRN was obtained from
[RCSB](https://files.rcsb.org/download/1CRN.pdb). A separate copy omitted only
CONECT/SSBOND/LINK annotations, preserving all deposited atom records and
coordinates. Both settings detected disulfides 3–40, 4–32 and 16–26, assigned
all six cysteines CYX without thiol hydrogens, and produced byte-identical
prepared PDBs, identical 642 atomic charges and 45 peptide links. Explicit
connectivity yields the same detected disulfides for either flag; an
unsupported explicit bond still raises an error. On Rocky, the common False
setting passed the full two-pass explicit-disulfide preparation and a separate
no-connectivity check, with all 11 focused preparation/topology tests passing.

Two frozen 2KS4 frames (0 and 19) passed the shared M3/M4 preparation path with
False: prepared, aligned and exact P2Rank-input bytes match their accepted True
outputs. Their existing downstream results remain applicable; P2Rank, ESSA and
clustering were not rerun. M5 already used False and retains its accepted
generation and downstream evidence.

The detector can return `ChainResidueSpec` dataclasses containing native
`UniqueResidueID` objects and NumPy scalar fields. An existing JSON receipt
failure for such explicit/disulfide specifications was corrected by copying
their complete fields into serializable records. No specification is discarded,
and the native objects passed to preparation are unchanged. Standard receipts
with an empty specification list retain that representation. The new recipe
and CLI hashes fence future checkpoints; running jobs retain their immutable
previous CLI, rather than changing preparation policy midway through a job.

This evidence establishes equivalence on the tested original controls and
ordinary disulfides, not arbitrary undeclared covalent chemistry. Nonstandard
crosslinks require explicit, supported connectivity; proximity alone is not
proof of a bond. Chemically correct element annotations remain an input
requirement. The malformed AAY/GGGS uploads were not used to justify this
setting, no automatic element correction was added, and their original files
and invalid-input diagnosis remain intact. Molecular preparation and disulfide
geometry checks retain their original limitations; this change adds no new
chemistry or molecular-accuracy claim.

Upstream API references: [systemPrepare](https://software.acellera.com/moleculekit/reference/moleculekit.tools.preparation.html)
and [nonstandard-residue detection](https://software.acellera.com/moleculekit/reference/moleculekit.tools.nonstandard_residues.html).
The installed 1.17.19 source, rather than changing online documentation, defines
the tested behavior. Its PDB2PQR disulfide check remains independent of this flag.

## Encrypted system-disk swap

[`configure_resources.py`](configure_resources.py) provisions an 18 GiB,
preallocated, root-only `/var/lib/dreamm-swap/swap.img` on the system disk, never
on `/extra`. It retains at least 8 GiB free and uses the existing systemd
cryptsetup/fstab machinery with a random `/dev/urandom` key on every activation.
The mapping is AES-XTS with a 256-bit key; no persistent key file is created.
`vm.swappiness=60` remains a balanced reclaim policy. The 16 GiB shared worker
swap ceiling leaves approximately 2 GiB of the 18 GiB swap for other services.

[`swap_direct_io.py`](swap_direct_io.py), installed as a cryptsetup
[`ExecStartPost`](swap-direct-io.conf), verifies the exact backing file and
enables loop direct I/O before swap activation. The small acceptance probe found
that buffered loop I/O could otherwise trigger an early memcg OOM while writing
swap. Direct I/O removes that recursive page-cache charge. Failure to enable it
fails the crypto activation instead of silently using the unsafe buffered path.
Only the official Rocky `cryptsetup` command package was added; no scheduler or
new resident daemon was introduced.

Swap may hold scientific data for the current boot. Encryption protects its
on-disk contents; privileged live-memory access and a hypervisor that captures
RAM remain outside that guarantee. Keys are discarded on deactivation/reboot,
so this configuration does not support hibernation. The backing directory/file
are mode 0700/0600. Worker core dumps are disabled. `crypttab`, `fstab`, the
cryptsetup drop-in and the swappiness sysctl provide persistent activation.
Journald's `SystemKeepFree=8G` also protects system-disk headroom.

## Queue and execution boundary

The root coordinator accepts only the existing bounded
`dreamm-web-queue/1` submit/status protocol through its private Unix socket.
Only root and the PHP Unix identity can connect. Per-job capabilities are hashed,
idempotency keys are bound to their input, and uploaded files are bound to the
capability and source hash. The queue retains a process-lifetime lock and uses
SQLite transactions. There are at most two complete scientific jobs at a time,
with atomic claims before worker threads start. A third job stays queued.

Workers use a distinct systemd DynamicUser identity for each job in fixed systemd
template units. The coordinator writes a short, explicit per-job identity name
under `/run/systemd/system`; implicit template identities are not unique.
[`units-tmpfiles.conf`](units-tmpfiles.conf) creates that standard runtime unit
directory at boot. Ownership is handed off only after input preparation, and
retained files are sealed back to root after the unit stops, protecting against
UID recycling. Workers have no network, privileges, host home directories, other
jobs or queue/publication access. Their scientific code, runtime and database
are read-only. Only the current job and private temporary files are writable.
The scientific CLI receives validated input bytes and fixed administrator-owned
configuration.

The shared [`dreamm-science.slice`](dreamm-science.slice) enforces:

| Resource | Current policy |
| --- | --- |
| CPU | 15 equivalents aggregate; equal per-job CPU weights, no individual quota |
| RAM | 12 GiB soft reclaim threshold; 13 GiB hard aggregate ceiling |
| Swap | 16 GiB aggregate; no individual ceiling below the shared pool |
| Tasks | 512 per worker; 1,024 in the pool |
| Total scientific duration | 24 hours per job |
| Stage deadlines | Up to 24 hours, always bounded by the remaining total deadline |
| Scratch/files | Available data capacity; no fixed per-job scratch/file-size ceiling |

A single job can borrow the whole pool. Two runnable jobs share CPU by weights,
and unused CPU/memory is available to the other job; there is no fixed 50/50
partition. The RAM cap leaves approximately 2.36 GiB physical RAM outside the
scientific pool. The coordinator retains its separate 512 MiB/64-task limits.
HHblits still uses exactly 15 threads and its original scientific arguments.
Qualified tool-local JVM heaps also remain unchanged: 4 GiB for ProtDCal,
256 MiB for its small serialization helper, and 2 GiB for P2Rank. These are
application heap limits, not per-job RAM partitions. A larger tool-specific
allocation may still fail explicitly; this policy does not claim unlimited
scientific capacity or qualification of different JVM invocations.

Admission replaces the former 14 GiB host-RAM check with shared RAM/swap
headroom, host available memory, and clean inactive file-cache reclamation.
The small startup checks require 512 MiB memory headroom and 256 MiB writable
data capacity above the kernel reserve, rather than a prediction of total job
size. Jobs report the actual gate when they must wait. Worker `/tmp` and
`/var/tmp` bind to their own `/extra` scratch directory, protecting the system
disk. Privileged publication also checks the 5 GiB physical reserve while copying.

Five-second monitoring selects one offender if host RAM or writable storage
becomes critical. Each worker uses `OOMPolicy=kill`; the parent is not an OOM
group. A leaf OOM stops that job tree, not both jobs. The old global host-OOM
counter abort rule is removed. Storage pressure is handled once per incident,
so a retained failed job does not automatically cause a second job's termination.
Unit lifetime binding still stops workers if their coordinator fails. Interrupted
attempts become failed with checkpoints retained; they are not automatically
duplicated. Finite VM capacity can still cause a legitimate resource-limited
failure, and swap does not provide the performance of additional physical RAM.

Scientific admission additionally requires the root-owned
`queue/scientific-admission.enabled` marker. Keep it absent until runtime
configuration and scientific staging acceptance are ready. Qualification completed
with only named acceptance jobs admitted. After that qualification, the owner
authorized general scientific admission for private manual testing. The marker
is now present, the qualification allowlist is empty, and ordinary jobs perform
their own reference prediction. No frozen qualification reference is injected.

Authenticated queued-job status reports the actual admission gate: administrator
disablement, incomplete installation, missing data mount, active worker, RAM or
storage shortage, or readiness for the next check. Scheduling uses the same
gate function and the shared resource policy above. The initial manual-admission
correction used the former thresholds; those have now been superseded.

## Manual admission and upload correction

The original three manual submissions had been queued solely because the general
admission marker was absent. M1 and M3 completed once general admission was
enabled, without a qualification allowlist or injected reference. Their execution
initially remained serial under the former safety policy. Queued pages and polling
now show the shared admission check's concrete reason instead of a generic wait.

M2/M4 now accept `.pdb`, `.cif` and `.mmcif`. PHP preserves the original bytes
and format, performs bounded text preflight and stages an application-generated
`.pdb` or `.cif` filename. The coordinator validates the format/checksum contract.
[`inspect_upload.py`](inspect_upload.py) invokes the existing complete source
reader under the installed Python inside the same isolated job, checking model
inventory before calculation. PDB model counts remain independently checked;
mmCIF counts are authoritative only after parsing. Uploads now allow exactly
100,000,000 bytes for either format; the 20,000-model safety bound is unchanged.
Apache and PHP cap total requests at 101,048,576 bytes, allowing 1 MiB multipart
overhead. PHP's upload limit, application validation, coordinator handoff and
worker/source-reader admission all enforce the same file limit. Temporary
uploads remain on `/extra`; PHP still has 256 MiB per process. PDB preflight
releases its full-size tokenizer buffer before staging. No molecular parser runs inside PHP
or the privileged coordinator. Parser errors become explicit failed input
validation, never successful empty predictions.

Focused size checks accepted exact 100 MB PDB and mmCIF uploads through PHP
HTTP submission into the preview queue, with no scientific execution. Native
Rocky coordinator handoff and worker readers accepted a 100 MB single-model PDB
and a 100 MB 20-model mmCIF (padding comments on retained inputs); both readers
rejected one extra byte. Real Apache/PHP HTTPS requests distinguished an
at-limit file from an oversized file without starting jobs. These are input
admission checks, not predictions on new large structures. The existing browser
frame limit (10 MB), model count, queue capacity, timeouts, shared worker limits
and storage reserve were preserved.

Two retained private PDB uploads labelled every atom as carbon. Separate copies
changed only element fields (columns 77–78); atom/residue identifiers and input
coordinates were byte-preserved. Both passed the original two-pass preparation
with `guess_bonds=True`, and the original uploads retained their hashes. This
confirms invalid input annotations as the cause of those preparation failures;
no downstream prediction was rerun. No automatic element repair or scientific
special case was added. Original failures now display concise correction
guidance. A bounded, recognized MoleculeKit bonding diagnostic also maps to
input-focused advice; raw stack traces and paths remain private.

Active status polling redirects to the existing results URL only when the job
has succeeded and its published manifest and complete file inventory are
available. Missing/malformed publications never trigger navigation. Failed and
cancelled jobs stop polling without a refresh/redirect loop. Direct completed
status access, manual result links, session authorization and recovery keys are
preserved. Browser checks cover a real completed publication and a simulated
failure; lightweight polling tests cover all five modes. No scientific job was
started to test redirection.

Focused native HTTPS regressions used an uploaded single-model 1RLW mmCIF and
the complete uploaded 20-model 2KS4 mmCIF. Both completed without qualification
references. M2 matched all 95 raw labels and seven calls/terminal flags; M4
retained all 20 frames, 11 reference calls and six ranked sites. All 20 P2Rank
frame bytes matched the qualified mmCIF-by-ID case. The tests verified result
pages, all 5/50 protected downloads, hashes, ZIP CRC, viewer frame mappings and
cross-session denial. `.cif`/`.mmcif` submissions with the same request remained
idempotent. Wrong extensions, format mismatches and binary content were rejected
by PHP; an incomplete atom-site table was rejected by the scientific reader
before any calculation. Ten focused coordinator tests and PHP upload/status
tests cover the changed contract and unchanged admission boundaries.

The original manual PDB initially failed at scaling-receipt storage after feature
extraction. The resource-policy work below resolves that defect without rerunning
its preparation, HHblits, ProtDCal or other completed upstream calculations.

## General receipts and verified recovery

[`receipt_chunks.py`](../../src/dreamm_m1/receipt_chunks.py) now accepts every
valid source SHA-256. It preserves the existing schema, physical 8 MiB parts,
ordering, complete file-set checks, per-part and whole-file hashes, and an atomic
completion index. The former protein allowlist and 64 MiB logical ceiling are
removed. Logical sizes remain bounded by the caller's work/resource budget.
Existing large, unchunked feature checkpoints are streamed without rewriting.
The iterator validates bounded blocks; existing JSON consumers materialize the
verified result without an explicit second full reassembly buffer. Monolithic JSON
consumers still need memory proportional to their matrix; cgroup limits remain
the final practical constraint, not a promise of unlimited input capacity.

The modern completion checks understand chunked scaling receipts. Remaining
ensemble-stage deadlines are clipped to the time left after reference prediction.
No feature, numerical precision, scaler, classifier or postprocessing rule changes.

[`recover_inference.py`](recover_inference.py) is an administrator-only
continuation through the same job unit and publication path. Authorization binds
the old attempt, exact run receipt and complete feature-checkpoint hash. The
original checkpoint verifier rechecks scientific inputs, residue mappings and
ordered features before original-model inference. Failed logs/partial predictions
are retained under that job's recovery history. The queue retains its existing
job ID/capability, assigns a new fenced attempt, and records the continuation's
application and upstream hashes. No public request can supply a recovery path.

The recovered PDB has 1,256 residues, 793 eligible rows and 11 final calls.
Seventy-six upstream files were verified unchanged; only inference and export
completion executed. The ZIP passed CRC and all published artifacts passed SHA-256.

Focused resource acceptance verified:

- 18 GiB encrypted swap and its direct-I/O activation hook survived reboot,
  with 8.39 GiB root space free. The shared slice, temporary unit directory,
  enforcing SELinux, private listener and general admission were verified after
  boot. Existing authenticated results/downloads remained available and another
  session was denied. No workers or temporary acceptance overrides remained.
- A 128 MiB disposable cgroup used 48,607,232 bytes of encrypted swap under a
  48 MiB soft threshold. A separate 64 MiB/no-swap probe produced a job-local
  OOM; the independent scientific unit survived and subsequently completed.
- Two real native inference continuations overlapped under distinct UIDs and
  shared limits. Peer files, `/proc` access, signals, host writes, queue reads
  and network address families were denied. Per-worker CPU/memory/swap limits
  were unpartitioned; the parent enforced the aggregate pool. A third queued
  submission stayed queued while both slots were occupied.
- Frozen O95425-2 reproduced all 1,544 raw labels and 69 calls/flags; its
  24,501,090-byte scaling receipt was byte-identical to the retained native
  result (`37485692f6e097304ab74787193535debea11d6f4c270abff209dff61e9fdb64`).
  No upstream feature stage was repeated.
- Two small full 1RLW runs completed during queue qualification with seven calls.
  Initial pre-science identity/receipt-compatibility failures were preserved and
  corrected; they were not reported as scientific-empty results. No large native
  feature/ensemble benchmark, load test or performance comparison was conducted.
- Four focused receipt tests cover ordinary/oversized receipts, the previous
  fixture, output beyond 64 MiB, legacy unchunked checkpoints, corruption,
  source mismatch, extra files and resource-budget failures. Eleven coordinator
  tests cover dynamic admission, two-slot claims and fencing.

## Web staging and SELinux

Owner-authorized public staging is **https://83.212.81.125**.
[`apache-public.conf`](apache-public.conf) binds that IPv4 address on port 443
with a publicly trusted Let's Encrypt IP certificate. The optional administrative
`127.0.0.1:8443` listener retains its original local certificate. Both include
[`apache-application.conf`](apache-application.conf), which requires Apache
Basic authentication on forms, APIs, results, downloads, recovery and assets.
The bcrypt password database is outside webroot at
`/etc/httpd/auth/dreamm-staging.htpasswd` (root:apache, 0640). Credentials are
provided separately, never in Git, URLs, request logs or this document. The
application's session/job-capability checks still apply after the staging login.
Tunnel sessions do not automatically become sessions on the public IP; restore
existing jobs with their normal private recovery keys.

[`apache-acme.conf`](apache-acme.conf) binds IPv4 port 80. It serves only
`/.well-known/acme-challenge/<token>` from root-owned `/var/lib/dreamm-acme`.
Other HTTP paths return 404: no application or password prompt over plaintext.
Port 80 remains available for renewal, without bypassing HTTPS authentication.

Unused image-default `rpcbind.service`, `rpcbind.socket` and `nfs-client.target`
were disabled after confirming no NFS mounts, exports or application dependency.
TCP/UDP 111 no longer listens on either address family. The effective inet
firewall permits SSH, link-local DHCPv6 and required ICMP. Its only added accept
rules are destination-specific IPv4 TCP 80/443 for `83.212.81.125`, in runtime
and permanent configuration. There is no IPv6 web listener or IPv6 web accept
rule. The cloud firewall was not changed.

The main CSP and opaque Mol* iframe sandbox are preserved. Published scientific
CSV/PDB/PML/XLSX/ZIP bytes are retained. The renderer adapter translates exported
insertion-coded residue labels through explicit author/prepared mappings, without
changing the scientific exports. Only complete successful attempts can be
published. Apache authentication initially blocked the opaque renderer's
anonymous script requests. When Apache supplies an authenticated `REMOTE_USER`,
the renderer now uses credentialed CORS for exactly its two SRI-pinned scripts.
Only those immutable script responses allow origin `null` and credentials;
application APIs, viewer maps and structures have no such CORS permission.
The sandbox retains `allow-scripts` without `allow-same-origin`; the parent CSP
and the renderer's network restrictions were not weakened.

### IP certificate operation

Certbot 5.10.0 runs in `/opt/dreamm/acme` on official Rocky Python 3.12.16,
separate from scientific Python. Its 18 wheels were verified against official
PyPI hashes and installed with `--require-hashes`; the reproducible closure is
[`certbot-requirements.txt`](certbot-requirements.txt). The selected Let's Encrypt
[`shortlived` profile](https://letsencrypt.org/docs/profiles/#shortlived) issues
IP certificates lasting approximately 160 hours. The initial certificate covers
only `83.212.81.125`, expiring **2026-12-14 22:30:17 UTC**. Account and ECDSA
private keys were generated on NEW-VM and remain root-private. Registration
used no email address rather than inventing one.

Reproduce the client with official Rocky `python3.12`/`python3.12-pip` packages,
`python3.12 -m venv /opt/dreamm/acme`, and its pip `install --require-hashes -r`
the lock above. Configure the Apache includes and password file before exposure.
Label `/var/lib/dreamm-acme(/.*)?` as `httpd_sys_content_t` and
`/etc/letsencrypt(/.*)?` as `cert_t`. Use interactive `htpasswd -B -C 10` when
rotating the password; never pass a password as a command argument. Issue with:

```sh
sudo /opt/dreamm/acme/bin/certbot certonly --non-interactive --agree-tos \
  --register-unsafely-without-email --webroot -w /var/lib/dreamm-acme \
  --ip-address 83.212.81.125 --required-profile shortlived \
  --cert-name dreamm-staging-ip --key-type ecdsa --elliptic-curve secp256r1 \
  --deploy-hook /opt/dreamm/deploy/rocky/acme-reload.sh
```

The lineage is `/etc/letsencrypt/live/dreamm-staging-ip/`.
[`dreamm-cert-renew.timer`](dreamm-cert-renew.timer) is enabled and checks four
times daily, randomized by up to 30 minutes, with persistent catch-up. Its
[`service`](dreamm-cert-renew.service) uses Certbot's due/ARI logic, checks at
least two days of validity and reports failure through systemd.
[`acme-reload.sh`](acme-reload.sh) restores certificate labels, checks Apache
configuration and reloads gracefully after successful issuance/renewal.
Maintenance commands:

```sh
sudo /opt/dreamm/acme/bin/certbot renew --cert-name dreamm-staging-ip \
  --dry-run --run-deploy-hooks
systemctl list-timers dreamm-cert-renew.timer
systemctl status dreamm-cert-renew.service
journalctl -u dreamm-cert-renew.service
```

The renewal dry run passed against the Let's Encrypt staging CA, including the
real deploy hook, while preserving the trusted production certificate. A normal
renewal-service invocation passed too. Short validity makes timer/service failure
review essential; a dry run cannot prove future network or CA availability.
Protect CA/TLS keys and credentials in any future backup policy.

External Windows trust/IP-name checks passed without certificate exceptions.
All five forms, CSRF/invalid-submission checks, existing M1–M5 status/results,
hash-verified archive downloads and cross-session denials passed behind Basic
authentication. Anonymous/incorrect-password requests were denied, including
renderer assets. Chrome 158 rendered the actual M5 Mol* scene, three-frame
navigation and ranked-site highlighting (110 associated atoms), including a
390-pixel mobile layout. Optional Mol* data-URI WASM requests remain CSP-blocked
with working fallback rendering. XR/blob-extension warnings and the missing
favicon were recorded, without weakening CSP or adding unrelated changes.
No scientific calculation was repeated for HTTPS acceptance.

ZIP, CSV and viewer-map construction runs inside the existing unprivileged job
unit. After that unit stops, the root broker promotes only bounded, hash-verified
regular files using no-follow file descriptors. Scientific parsing never runs as
root. Failed parsing leaves the scientific outputs private for diagnosis.

The dedicated PHP-FPM unit also has a read-only system view and can write only
its socket/log directories and private sessions, uploads and temporary files.
Published results and static resources are read-only to PHP. Scientific runtime,
jobs and queue files are inaccessible to PHP. The four original manual/video/
compound/dataset resources were migrated as read-only data, checked against the
retained inventory, and retrieved through HTTPS with matching hashes. A fixed
Apache alias list sends historical download routes to the sole front controller;
arbitrary PHP filenames remain denied.

The `dreamm_queue.te` SELinux module grants the PHP domain Unix-stream
`connectto` access to the coordinator's service domain. Filesystem access is
still limited by the specifically labelled, root:apache queue directory/socket,
and every request is checked using peer credentials and capabilities. No network
connect boolean or permissive domain is enabled.

## Retention and recovery

Published complete-results ZIPs include all individually downloadable scientific
artifacts, `DREAMM-analysis.txt`, `viewer-map.json`, and computed per-frame ESSA
score JSON files under `default/essa/`. Existing native archive members remain
unchanged; matching standalone downloads are not duplicated. The ensemble
`zip-members.json` inventory covers the expanded archive. Publication parsing
and ZIP composition remain inside the unprivileged job unit. The native CLI
exports and scientific calculations are unchanged.

The shared results template uses compact prediction checkboxes and wrapped,
fixed-layout columns, including the terminal/gap flag, in public and authorized
administrative views. Desktop/mobile browser checks cover table width and
existing residue, site and conformation selection.

Terminal web jobs, their publications and inactive sessions expire after seven days. Unreferenced
uploads expire after two days. The retention code covers only this deployment's
job/upload roots. Retained qualification evidence, the source database, runtime
and administrator receipts are excluded. When space is insufficient, new jobs
stay queued with an explicit reason. PHP uploads require a small 64 MiB usable
buffer plus their input size above the kernel-enforced filesystem reserve.

Inspect `journalctl -u dreamm-coordinator`, `systemctl status dreamm-job@<id>`
and the private job logs to diagnose failures. A restart stops bound jobs and
preserves their checkpoints. Do not edit a running attempt, delete its lifetime
lock, force claims or rerun expensive completed stages without verified inputs.

For planned maintenance, close admission and let an active job finish before
stopping `dreamm-coordinator`. An unexpected coordinator restart terminates its
bound worker tree and marks that attempt failed, preserving its checkpoints.
Resume only after verifying stage inputs and completion evidence; there is no
automatic scientific retry. A publication-only failure can be repaired through
[`rebuild_publication.py`](rebuild_publication.py) in the same unprivileged job
unit after verifying the completed scientific artifact manifest. Never run its
scientific parsers as root. The temporary unit override must be removed afterward.

Back up SQLite using its online backup API, together with the corresponding
private job/publication data and configuration, before major maintenance. An
integrity-checked local SQLite acceptance backup exists under
`/var/lib/dreamm-deployment`; this is not an off-VM disaster-recovery backup.
An automated off-VM backup destination and restore policy are not yet configured.
Preserved failed qualification attempts are administrator evidence outside the
normal job-retention tree, and need explicit review before eventual removal.
Journald is bounded to 512 MiB persistent/128 MiB runtime and 14 days; distribution
log rotation covers Apache. Recovery keys, session cookies and scientific request
bodies must not be added to operational logs or Git.

Apply OS updates while jobs are idle. After a reboot, verify the UUID-backed
`/extra` mount, enforcing SELinux, key-based SSH/sudo, service health and the DSSP
library compatibility receipt. Keep admission closed if any check fails.

SSH password and keyboard-interactive authentication and direct root login were
disabled only after a successful key login and sudo check. A timed rollback was
armed during the change and cancelled after a fresh successful check.

## Qualification status

The five real PHP-to-socket submission paths, CSRF, cross-session rejection,
queued-result protection and idempotency passed over verified loopback TLS.
Eleven focused coordinator/publication checks passed locally. Frozen M2 multichain/insertion
and M5 empty/positive exports passed the new publication/viewer adapter, retaining
the original ZIP bytes and all artifact hashes. These are adapter tests.

The database migration completed with all 11 pinned file SHA-256 values and both
relative links verified (92,752,937,470 regular-file bytes). No second database
copy or archive was created. The documented Full installation completed with
Python 3.14.10, Java 21, P2Rank 2.5.1 and Julia 1.10.13, preserving the scientific
locks. Fresh actual classifier inference on the four retained feature controls
matched all 2,168 raw labels and all 88 final calls/terminal flags, with 727
ordered features. This is fixed-feature qualification, not four new full runs.
All five modes subsequently completed through actual HTTPS submission, PHP,
the Unix socket, an isolated scientific worker and authenticated result retrieval:

| Mode / fixture | Analysis frames | Reference membrane calls | Ranked sites | Verified downloads |
| --- | ---: | ---: | ---: | ---: |
| M1 / 1RLW | 1 | 7 | Not applicable | 5 |
| M2 / two-chain 1PGA test with duplicate numbering and B11A | 1 | 9 | Not applicable | 5 |
| M3 / deposited 2KS4 | 20 | 11 | 6 | 50 |
| M4 / local 2KS4 ensemble | 20 | 11 | 6 | 50 |
| M5 / 1RLW, two additional conformations, `-w 0.4` | 3 | 7 | 1 | 16 |

M1 and M2 used fresh HHblits. M3/M4 reused the exact validated, hash-verified
2KS4 M1 reference and Conservation vector, while preparation, P2Rank, filtering,
ESSA, clustering and exports executed natively on Rocky. M5 reused the newly
completed 1RLW M1 reference and generated two new conformations with Julia;
preparation, P2Rank and downstream analysis then executed on all three frames.
The default P2Rank profile was recorded for these acceptance cases. M3 and M4
each retained all 20 frame-specific ESSA files. The M5 site occurs in two of
three frames; ESSA was calculated for the two frames with eligible interface
pockets, as required by the established workflow. This is a computational site,
not evidence of experimental binding or thermodynamic occupancy.

The M2 preparation/export preserves 112 residues across chains A/B and the B11A
insertion code. Its 96 raw labels and nine final calls/flags match the retained
qualification result exactly; all 55,888 descriptor values and the Conservation
vector agree numerically. Every mode passed artifact SHA-256, ZIP CRC, frame/residue viewer
mapping, authorized downloads and cross-session denial. These fixtures qualify
the tested Rocky execution paths; they do not establish new accuracy claims for
other protein classes or every possible input size. No performance or load
benchmark was conducted.

Fresh Rocky M1/1RLW completed through web submission and isolated execution:
126 residues, 95 raw labels identical to the control, and seven byte-identical
final calls/flags. All 62,874 values across the 499 descriptor columns agree
numerically. The prepared PDB is byte-identical. Fresh HHblits changed 122/126
Conservation values (maximum absolute difference 0.006312283575211464), without
changing any raw or final prediction. This remains the known 15-thread search
repeatability limitation. Accepted roundoff differences are recorded, not tuned.
Publication was resumed from the completed artifacts after correcting the viewer's
handling of mmCIF null insertion markers; no scientific stages were repeated.

Initial configuration permissions, DSSP loader compatibility and the M2 path
assumption failed before scientific completion and were corrected explicitly;
their diagnostic evidence is preserved. No failed stage was represented as a
negative scientific prediction. The classifier, scaler, 727 feature order,
167 zero-filled columns, residue conversions and scientific algorithms were not
changed by deployment fixes.

## Reproducible configuration

The credential-free, actual configuration is retained in
[`apache-staging.conf`](apache-staging.conf), [`php-fpm.conf`](php-fpm.conf),
[`sshd.conf`](sshd.conf), [`mount.conf`](mount.conf) and
[`journald.conf`](journald.conf). Certificates, private keys, installation
receipts, uploads, scientific data and operational logs are excluded from Git.
The existing service templates and SELinux source are stored alongside them.

Provision through official Rocky repositories: `httpd`, `mod_ssl`, the PHP 8.3
AppStream with `php-fpm`, `php-cli`, `php-common`, `php-pdo`, and the documented
standalone compiler/bootstrap prerequisites. Configure the dedicated FPM pool;
disable the unused default HTTP/SSL listeners and default FPM pool. Generate
the staging certificate on the destination, never from a repository key.
Install the templates under `/etc/systemd/system`, with the mount guard for
Apache and FPM; run `daemon-reload`, `httpd -t`, `php-fpm -t` and enable the
coordinator, Apache and FPM. Apply the specific SELinux file contexts and build
`dreamm_queue.te`; keep SELinux enforcing. The `RequiresMountsFor`/`BindsTo`
guards and UUID mount are mandatory, including when recovering from a failed
data mount. The fstab `nofail` preserves administrative boot access while these
guards prevent application writes to the underlying system disk.

Before qualification, leave the scientific-admission marker absent. Enabling
that marker permits execution only through the two-slot admission and monitoring
checks above. Public exposure and DNS cutover require separate owner approval.
During acceptance, a root-owned private `queue/qualification.json` can admit
specific job IDs while the general marker remains absent. Its optional frozen
reference input is copied and hash-checked into that job's private directory.
It is not a public request option or a shared cross-submission HHblits cache.

The updated guest reports MDS and MMIO stale-data microcode limitations and a
vulnerable speculative-store-bypass status. No mitigation was disabled. Guest
application changes do not establish that the cloud host's microcode or SMT
configuration is safe.

Final acceptance restarted the coordinator, PHP-FPM and Apache normally, without
manual socket relabelling. All five completed jobs retained their status, rendered
results and hash-identical downloadable archives; cross-session requests remained
denied. A new session recovered M5 through its private recovery key. SELinux
stayed enforcing with no new AVC denials. The root-private SQLite backup passed
`quick_check`. No scientific worker or temporary publication unit override remained.
The effective firewall on both interfaces retained SSH/DHCPv6 only; the sole
web listener stayed `127.0.0.1:8443`. General admission remained closed during
this initial acceptance; it was enabled later only for the owner-authorized
private manual tests described above.

Public password-protected IP staging was authorized on 2026-12-08. Production
DNS and removal of the staging gate still require owner authorization.
Resolve or explicitly assess the cloud
host mitigation limitations and define off-VM backup/restore arrangements. No
OLD-VM, DNS, public Git branch, tag or release was changed by this deployment.
