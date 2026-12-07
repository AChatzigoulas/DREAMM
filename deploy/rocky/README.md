# Rocky staging deployment

The standalone scientific baseline is `dev` at
`8199ac3b9379b380150335ccfe6b0da30b8696c7`. Deployment changes belong to the
local `codex/rocky-staging-20261207` branch. The web snapshot originates from
the previously accepted workspace `web/v1`; `web-snapshot.json` records its
original file identities before deployment-specific corrections.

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
The host firewall permits SSH and DHCPv6-client; HTTP/S remains closed externally.
PHP 8.3.37 comes from Rocky's PHP 8.3 AppStream. Apache and PHP-FPM use their
distribution security updates.

The 120 GiB `/dev/vdb` holds ext4, labelled `dreamm-data`, UUID
`62b9ec22-65a3-48fd-ba03-facb1cc39033`. It is mounted at `/extra` with
`nodev,nosuid`, a 1% filesystem reserve and a UUID-based fstab entry. Persistence
was verified after reboot. The underlying mountpoint has mode 000. Application
units require the mount and test `ConditionPathIsMountPoint=/extra`.

| Location | Purpose |
| --- | --- |
| `/extra/uniclust30_2018_08` | Exact unpacked database; read-only inside workers |
| `/extra/deployment/standalone` | Full checkout of the approved scientific commit |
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
No OLD-VM executable or installed environment is copied. Installed science is
not qualified on Rocky merely because download or installation succeeds.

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

## Queue and execution boundary

The root coordinator accepts only the existing bounded
`dreamm-web-queue/1` submit/status protocol through its private Unix socket.
Only root and the PHP Unix identity can connect. Per-job capabilities are hashed,
idempotency keys are bound to their input, and uploaded files are bound to the
capability and source hash. The queue retains a process-lifetime lock and uses
SQLite transactions. There is one heavy worker at a time.

Workers run as the separate non-login `dreamm-worker` user in fixed systemd
template units. They have no network, privileges, host home directories, other
jobs or queue/publication access. Their scientific code, runtime and database
are read-only. Only the current job and private temporary files are writable.
The unchanged CLI receives validated input bytes and fixed administrator-owned
configuration.

Initial limits are 12 GiB RAM, zero cgroup swap, 15 CPU equivalents, 512 tasks,
8 GiB sampled scratch and an eight-hour total deadline. Stage deadlines remain
explicit. HHblits retains its original 15-thread invocation. Ensemble numerical
thread settings come from the validated standalone profile.

Admission checks actual available RAM (14 GiB minimum for this reservation) and
reserves 12 GiB of data-volume headroom plus the 8 GiB job budget. Five-second
monitoring aborts on critical host RAM, new host OOM events, storage exhaustion,
scratch excess or a deadline. Unit lifetime binding stops the complete worker
when its coordinator fails. Interrupted attempts become failed with their
checkpoints retained; they are never automatically duplicated.

Scientific admission additionally requires the root-owned
`queue/scientific-admission.enabled` marker. Keep it absent until runtime
configuration and scientific staging acceptance are ready.

## Web staging and SELinux

Apache listens on `127.0.0.1:8443` only. Staging uses a locally generated,
90-day TLS certificate with localhost and the VM hostname as SANs. Automated
acceptance trusts that exact certificate. Public DNS, public HTTP/S firewall
rules and the production certificate remain cutover work.

Unused image-default `rpcbind.service`, `rpcbind.socket` and `nfs-client.target`
were disabled after confirming no NFS mounts, exports or application dependency.
TCP/UDP 111 no longer listens on either address family. The effective inet
firewall permits SSH, link-local DHCPv6 and required ICMP, with no RPC or HTTP/S
accept rule. The cloud firewall was not changed.

The main CSP and opaque Mol* iframe sandbox are preserved. Published scientific
CSV/PDB/PML/XLSX/ZIP bytes are retained. The renderer adapter translates exported
insertion-coded residue labels through explicit author/prepared mappings, without
changing the scientific exports. Only complete successful attempts can be
published.

ZIP, CSV and viewer-map construction runs inside the existing unprivileged job
unit. After that unit stops, the root broker promotes only bounded, hash-verified
regular files using no-follow file descriptors. Scientific parsing never runs as
root. Failed parsing leaves the scientific outputs private for diagnosis.

The `dreamm_queue.te` SELinux module grants the PHP domain Unix-stream
`connectto` access to the coordinator's service domain. Filesystem access is
still limited by the specifically labelled, root:apache queue directory/socket,
and every request is checked using peer credentials and capabilities. No network
connect boolean or permissive domain is enabled.

## Retention and recovery

Terminal web jobs, their publications and inactive sessions expire after seven days. Unreferenced
uploads expire after two days. The retention code covers only this deployment's
job/upload roots. Retained qualification evidence, the source database, runtime
and administrator receipts are excluded. When space is insufficient, new jobs
stay queued. PHP uploads preserve the same 12 GiB free-space floor.

Inspect `journalctl -u dreamm-coordinator`, `systemctl status dreamm-job@<id>`
and the private job logs to diagnose failures. A restart stops bound jobs and
preserves their checkpoints. Do not edit a running attempt, delete its lifetime
lock, force claims or rerun expensive completed stages without verified inputs.

SSH password and keyboard-interactive authentication and direct root login were
disabled only after a successful key login and sudo check. A timed rollback was
armed during the change and cancelled after a fresh successful check.

## Qualification status

The five real PHP-to-socket submission paths, CSRF, cross-session rejection,
queued-result protection and idempotency passed over verified loopback TLS.
Ten focused coordinator/publication checks passed locally. Frozen M2 multichain/insertion
and M5 empty/positive exports passed the new publication/viewer adapter, retaining
the original ZIP bytes and all artifact hashes. These are adapter tests.

The database migration completed with all 11 pinned file SHA-256 values and both
relative links verified (92,752,937,470 regular-file bytes). No second database
copy or archive was created. The documented Full installation completed with
Python 3.14.10, Java 21, P2Rank 2.5.1 and Julia 1.10.13, preserving the scientific
locks. Fresh actual classifier inference on the four retained feature controls
matched all 2,168 raw labels and all 88 final calls/terminal flags, with 727
ordered features. This is fixed-feature qualification, not four new full runs.
Native Rocky M1–M5, fresh HHblits, complete publication/retrieval and final service recovery must
be recorded from actual subsequent acceptance results.

Fresh Rocky M1/1RLW completed through web submission and isolated execution:
126 residues, 95 raw labels identical to the control, and seven byte-identical
final calls/flags. All 62,874 values across the 499 descriptor columns agree
numerically. The prepared PDB is byte-identical. Fresh HHblits changed 122/126
Conservation values (maximum absolute difference 0.006312283575211464), without
changing any raw or final prediction. This remains the known 15-thread search
repeatability limitation. Accepted roundoff differences are recorded, not tuned.
Publication was resumed from the completed artifacts after correcting the viewer's
handling of mmCIF null insertion markers; no scientific stages were repeated.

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
that marker permits execution only through the serial admission and monitoring
checks above. Public exposure and DNS cutover require separate owner approval.
During acceptance, a root-owned private `queue/qualification.json` can admit
specific job IDs while the general marker remains absent. Its optional frozen
reference input is copied and hash-checked into that job's private directory.
It is not a public request option or a shared cross-submission HHblits cache.

The updated guest reports MDS and MMIO stale-data microcode limitations and a
vulnerable speculative-store-bypass status. No mitigation was disabled. Guest
application changes do not establish that the cloud host's microcode or SMT
configuration is safe.
