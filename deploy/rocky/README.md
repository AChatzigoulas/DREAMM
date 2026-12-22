# DREAMM production operations

These are Rocky Linux server components, separate from the [standalone installer](../../INSTALL.md). Local research runs need neither Apache/PHP nor the public coordinator.

## Deployed application

The official service is **https://dreamm.ni4os.eu/**. HTTPS by IPv4 remains available at https://83.212.81.125/. Classic is public; Modern and `/admin/` require Apache administration authentication. Job status, structures, viewer maps and downloads require the user's session capability or recovery key. Administrative job access uses separate authenticated `/admin/jobs/<id>` routes and exposes no recovery key.

The deployed source commit, application hash and runtime identity are recorded in `/opt/dreamm/DEPLOYMENT.json`. Keep that record synchronized with the deployment checkout. Local production corrections do not alter published release tags or assets.

The wCLQ/ProtDCal descriptor-table limit is 64 MiB for the reduced table, unrounded table and merged 499-column output. Structure and fixed-data inputs retain their 8 MiB limits. The compiled Java helper and Python kernel must match the application's pins and installed runtime manifest; no descriptor formulas, identity checks or rounding rules change with this capacity correction.

## Host and storage

The host runs Rocky Linux 9.9 on x86-64, glibc 2.34, 16 vCPUs and 16 GiB RAM. It uses Rocky's maintained Apache and PHP 8.3 packages, with SELinux enforcing, firewall protection and CPU mitigations enabled. Do not copy OLD-VM executables or environments.

| Location | Purpose |
| --- | --- |
| `/extra` | UUID-mounted ext4, `nodev,nosuid`, with a 5 GiB filesystem reserve |
| `/extra/uniclust30_2018_08` | Exact verified database, read-only inside workers |
| `/extra/deployment/standalone` | Version-controlled deployment checkout |
| `/extra/deployment/runtime-v1.1` | Full scientific installation |
| `/opt/dreamm/web/v1` | Root-owned application snapshot; only `public/` is the webroot |
| `/opt/dreamm/deploy/rocky` | Root-owned queue, worker and publication tools |
| `/opt/dreamm/config/scientific.json` | Site-specific runtime configuration, not a release asset |
| `/extra/dreamm/queue/queue.sqlite` | Private queue, execution attempts and aggregate statistics |
| `/extra/dreamm/jobs` | Private inputs, attempts, scientific logs and results |
| `/extra/dreamm/web-data` | Private sessions, uploads, publications and public resources |
| `/run/dreamm/coordinator.sock` | Root:apache 0660 queue socket, with peer-UID checks |
| `/var/lib/dreamm-deployment` | Administrative records and pre-change backups |

The mountpoint beneath `/extra` is not writable when the data disk is absent. Units depend on `extra.mount` and require that `/extra` is mounted, preventing large writes to the system disk. The 120 GiB data disk holds 86.38 GiB of database files; it requires regular space checks and cleanup. Fresh database acquisition has different temporary-space requirements from reuse; see [INSTALL.md](../../INSTALL.md#disk-space).

## Runtime installation

Use the normal Full installer as a regular user with the existing verified database:

```sh
./install.sh --profile full --prefix /extra/deployment/runtime-v1.1 --config /extra/deployment/scientific.json --database /extra/uniclust30_2018_08 --msms-archive /path/to/msms_i86_64Linux2_2.6.1.tar.gz
```

The runtime uses Python 3.14.10, Java 21, MoleculeKit 1.17.19, HH-suite 3.3.0, DSSP 3.0.0, FreeSASA 2.0.3, vendor MSMS 2.6.1, P2Rank 2.5.1 and Julia 1.10.13/ProteinEnsembles 0.3.1. All scientific/transitive identities remain in [runtime locks](../../runtime/). No automatic dependency upgrades are performed.

On this Rocky host, signed `bzip2-libs` 1.0.8 provides `libbz2.so.1`, but the pinned DSSP/Boost binary expects `libbz2.so.1.0`. [system_libraries.py](system_libraries.py) verifies the package, required symbols, ownership and loader resolution before supplying that alias. It is an administrator tool for the documented deployment layout, not a generic non-root installer. Neither the scientific executable nor its pinned hash is changed. Preserve and recheck this prerequisite after relevant OS maintenance.

Runtime sealing, service ownership and namespaces are handled by [prepare_runtime.py](prepare_runtime.py), [worker.py](worker.py) and the systemd units. Do not run these deployment scripts against an ordinary standalone installation or install application code into an HTTP-writable directory.

## Queue, resources and recovery

PHP calls the coordinator's fixed Unix-socket API. It cannot execute scientific programs, read the private queue database or invoke privileged administrative commands. [coordinator.py](coordinator.py), [worker.py](worker.py) and [publish.py](publish.py) manage admission, isolated attempts and atomic publication.

| Policy | Current setting |
| --- | --- |
| Concurrent scientific jobs | Two independent complete jobs |
| Shared CPU budget | 15 CPU equivalents; equal per-job weights, no fixed half-host division |
| Shared RAM | `MemoryHigh=12G`, `MemoryMax=13G` |
| Shared swap | `MemorySwapMax=16G` |
| Tasks | 512 per job; 1024 shared |
| Job duration | 24 hours; stage deadlines bounded by remaining job time |
| Storage admission | Available writable space above the 5 GiB filesystem reserve |
| Startup headroom | 0.50 GiB memory and 0.25 GiB writable storage |

Persistent encrypted swap is on the system disk, provisioned up to 18 GiB while retaining at least 8 GiB free system-disk space. A random key is generated at boot and is not stored in Git or a backup. `vm.swappiness=60`. Sensitive scientific memory may enter encrypted swap; cold swap is not recoverable across reboot. [configure_resources.py](configure_resources.py) and the cryptsetup direct-I/O helper maintain this policy. No swap is placed on `/extra`.

Workers retain private network/filesystem isolation, restricted capabilities and process-tree cleanup. The pool protects web/SSH/OS headroom but cannot guarantee that every input fits. Stage progress comes from the existing stages; parallel feature and ProtDCal progress is displayed together while both are active.

Do not restart the coordinator/job units while jobs are active. A coordinator restart terminates its bound worker trees and preserves failed attempts/checkpoints; a stale heartbeat never permits duplicate execution. Resume only verified completed stages. [recover_inference.py](recover_inference.py) and [rebuild_publication.py](rebuild_publication.py) support narrow administrative recovery in the isolated worker environment. Never run molecular parsers or user inputs as root.

## HTTPS and application security

- `apache-public.conf` is installed as `00-dreamm-public.conf`, before the named-domain vhost. The IP vhost is the default, and DNS SNI selects the domain certificate.
- `apache-domain.conf` serves the official domain. `apache-acme.conf` preserves HTTP-to-HTTPS redirection and ACME challenges. Both certificate lineages use the existing renewal service/timer and Apache reload hook. Do not reissue certificates during application deployment.
- `apache-staging.conf` retains optional loopback-only administration/testing on port 8443. It is not the public entry point.
- Public routes use Classic. Apache and PHP guard administrative/development routes. The sandboxed Mol* iframe uses `allow-scripts` without `allow-same-origin`; the main CSP does not allow broad `unsafe-eval`.
- Uploads accept `.pdb`, `.cif` and `.mmcif` up to 100,000,000 bytes. Apache/PHP permit 101,048,576 bytes per multipart request. Source files are untrusted, stored outside webroot and parsed inside isolated workers.
- Private scientific downloads remain attachments with publication-integrity checks. Approved public PDFs and the tutorial can be viewed inline with byte-range support.
- Sessions and recovery keys are confidential. Domain and IP sessions are host-scoped; recovery can restore access. Do not log request bodies, recovery keys or cookies.

## Shared preparation policy

M1–M5 use `systemPrepare(..., guess_bonds=False, detect_specs=None)`. This avoids the modern detector's distance-guessed nonstandard-bond prepass, which was absent from the legacy preparation. PDB2PQR templates, peptide connectivity, pH 7.0 protonation, disulfide recognition and explicit unsupported-chemistry checks remain active. Charge mapping resolves proven residue identities without assuming that PQR serializes segments; native side-chain optimization is retained.

Selected alternate conformations are accepted only when identities are unambiguous. The original ProtDCal 470 descriptors, equivalent Python wCLQ 29 descriptors and exact Java serialization are retained. The descriptor branch and independent feature stages run concurrently before merging/scaling/inference. Supported ModelCIF label identities are used only where corresponding author identity columns are absent; source bytes remain unchanged.

## Administration and maintenance

`/admin/jobs` provides retained job history, sanitized diagnostics, timing, aggregate charts and CSV. Initial queue wait is kept across recoveries; execution sums recorded active attempt intervals, excluding inactive recovery gaps. Unknown timing is not invented. Statistics count user submissions once, not once per attempt.

`/admin/system` is read-only. The coordinator uses cached package information and refreshes system status every 15 minutes. The existing DNF download service and `dnf_maintenance.py` transaction callback refresh the same package snapshot after successful checks/transactions. The dashboard never runs package upgrades or repository refreshes. `dnf-automatic-download.timer` downloads updates only; installation and reboot remain administrative decisions.

Useful read-only checks:

```sh
systemctl is-active httpd php-fpm dreamm-coordinator
systemctl status dreamm-science.slice
systemctl list-timers dreamm-cert-renew.timer dnf-automatic-download.timer
findmnt /extra
df -h / /extra
swapon --show
getenforce
```

Apply maintenance only after jobs have drained. After a reboot, verify the mounted data disk, encrypted swap, enforcing SELinux, administrative key access, service health, library prerequisites and both HTTPS certificates. Keep admission disabled if an essential prerequisite is absent. Never disable security mitigations to improve performance.

## Retention and backup

Detailed job records, inputs, outputs and scientific logs retain the seven-day policy. Unreferenced uploads retain the two-day policy. Anonymous aggregate usage statistics are long-lived and contain no filenames, job IDs, structures, recovery keys or IP addresses. IP-based unique-user analytics remain disabled pending institutional approval.

For an external backup, preserve the complete Git repository/history, release assets, dependency locks and accepted scientific evidence. Separately protect production configuration, SQLite (using its online backup API), corresponding private jobs/publications, public resource manifest/files, verified runtime/database and administrative recovery records. Encrypt restricted backups; they must never be release attachments. Keep SSH private keys in the owner's existing secure key backup, not inside a project archive. Database/runtime downloads may be reacquired only when licensing and integrity permit; record symlinks and hashes.

A consistent application-state backup requires the SQLite snapshot and matching retained files. Copying an active WAL database as ordinary files is insufficient. Coordinate any external backup/retention policy explicitly; this release preparation does not perform that backup. Do not preserve expired confidential user data indefinitely under the label of reproducibility.

## Public manual and video

[Manual](https://dreamm.ni4os.eu/manual.pdf), [tutorial](https://dreamm.ni4os.eu/DREAMM_subbed.mp4) and [compound references](https://dreamm.ni4os.eu/PMP_modulators.pdf) retain their existing URLs. Approved resources can be replaced without editing application code:

```sh
sudo python3 /opt/dreamm/deploy/rocky/stage_resource.py manual /path/new-manual.pdf
sudo python3 /opt/dreamm/deploy/rocky/stage_resource.py video /path/new-tutorial.mp4
sudo restorecon -R /extra/dreamm/web-data/resources
```

The helper atomically replaces the manifest pointer and preserves the previous versioned file. The approved manual has SHA-256 `1f7bcb344f87dfd25bb2b9752c54366bb95b5ff74315508a91982bb364824a00`; the approved tutorial has SHA-256 `98b59d1a643290e6a901748442cea803450f1207b942418d958b5dc63a59e37f`.

## Scientific evidence

Retained fixed-feature controls reproduce 2,168 raw classifier labels and 88 final calls/terminal flags. Native Rocky M1–M5 workflows, fresh HHblits, residue/charge mapping, authorized results/downloads and service recovery passed their accepted checks. Later targeted cases cover generated ensembles, ModelCIF, alternate conformations and complete scientific exports. HHblits repeatability limitations and accepted machine-precision differences are distinct from prediction regressions. No scientific calculation was repeated for release packaging.

Keep private receipts and detailed evidence in the protected external project archive. The repository retains implementation/tests and scientific/runtime pins, not confidential jobs or administration credentials. The [developer guide](../../DEVELOPERS.md) describes the source mapping and publication process; [third-party conditions](../../THIRD_PARTY_NOTICES.md) still govern distribution.
