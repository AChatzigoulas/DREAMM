# Install DREAMM on Linux

This guide installs DREAMM v1.1.1 for local analyses. To use DREAMM without installing software, visit the [webserver](https://dreamm.ni4os.eu/).

## Choose Basic or Full

| Bundle | Use it for |
| --- | --- |
| **Basic** | Predicting membrane-penetrating residues with M1/M2. |
| **Full** | Everything in Basic, plus pocket analysis with M3/M4 and ExProSE generation with M5. Includes P2Rank, spreadsheet exports and Julia/ExProSE, even if you only use M3/M4. |

Both bundles use the same membrane predictor. You can upgrade Basic to Full later.

Review the [third-party licence conditions](THIRD_PARTY_NOTICES.md) before installation, particularly those for MoleculeKit and MSMS.

## Before you start

You need:

- **x86-64 Linux with glibc** and a writable installation location owned by your account. Run the installer as your own user.
- **Python 3.9 or later**, available as `python3`, plus **Git, GCC, G++, make and tar**. These start the installer and build required components. DREAMM installs its own scientific Python and Java. If the tools are already available, no additional host installation is needed.
- **Internet access with working HTTPS certificate verification.** Full setup also downloads Julia packages and graphics libraries, including when other download archives are cached.
- **The MSMS archive and database location** below, with sufficient [disk space](#disk-space).

If tools are missing, use your distribution's packages or ask your administrator. For example, on Debian/Ubuntu with administrative access and Python 3.9 or later available:

```sh
sudo apt update
sudo apt install python3 git build-essential tar ca-certificates
```

These are distribution-specific examples; sudo access is not required to run DREAMM's installer.

### Obtain MSMS

Download `msms_i86_64Linux2_2.6.1.tar.gz` from the **[official MSMS 2.6.1 release](https://github.com/sannerlab/downloads/releases/tag/msms-2.6.1)**. Review the [vendor's licence](https://sannerlab.github.io/software/msms/license.html), particularly its academic and non-academic usage terms.

Save the archive in `~/Downloads/` without extracting it. DREAMM will find it there or ask for its location. The installer verifies it automatically. Both Basic and Full require MSMS.

### Choose the database location

DREAMM requires **UniClust30 2018_08 in HH-suite format** for sequence Conservation. Use this exact release rather than another UniClust database.

- **Already installed:** select the directory containing files such as `uniclust30_2018_08_a3m.ffdata`. DREAMM verifies and uses it in place.
- **New download:** choose a directory on a volume with at least **124 GiB free** and support for symbolic links. The installer downloads, extracts and verifies the database for you.

The database may be stored separately from DREAMM. It must retain the required files and symbolic links.

## Install and run your first prediction

Use the full clone, including its history, so the installer can locate the required scientific assets:

```sh
git clone --branch v1.1.1 https://github.com/AChatzigoulas/DREAMM.git
cd DREAMM
./install.sh
```

For a fresh installation, the installer asks:

1. **Basic or Full:** press Enter for Basic, or type `full` for all five modes.
2. **MSMS location:** if the archive was not found automatically, enter its path.
3. **Database location:** enter the existing database directory, or press Enter and provide a location for downloading it.

The installer downloads the remaining dependencies, verifies them and configures their paths. After it finishes, add the command to your PATH:

```sh
export PATH="$HOME/.local/bin:$PATH"
dreamm --version
```

Add the `export` line to your shell startup file to use it in future terminals. Run the included example from the checkout:

```sh
dreamm run --mode M2 -i examples/1rlw/source.pdb
```

The command prints the results directory. Open `exports/membrane.csv` for the predictions, or extract `exports/DREAMM-results.zip` for the complete results. See the [input and results guide](USAGE.md) for M1–M5 commands and interpretation.

The default installation is `~/.local/share/dreamm`, with its launcher in `~/.local/bin`. To upgrade Basic to Full, return to the same checkout and run:

```sh
./install.sh --profile full
```

Use the same prefix and configuration if you chose custom locations. The installer reuses the database and installed components. Repeating installation on a Full setup retains Full support.

## Disk space

| Component | Space to provide |
| --- | --- |
| Existing UniClust30 | **86.38 GiB occupied**. It is verified in place; no additional database copy or download reserve is required. |
| New download and extraction | **At least 124 GiB free** on the database volume: 24.86 GiB archive, 86.38 GiB expanded data and a 12 GiB acquisition reserve. The compressed archive is retained. |
| Extraction from a complete cached archive | **At least 99 GiB additional free** for expanded data and the reserve. Interrupted downloads also need space for the remaining archive bytes. |
| DREAMM installation | **6 GiB free** before installing missing components. A tested Full installation occupied about 4 GiB. Rechecking a complete installation does not reserve another 6 GiB. |
| Analyses and results | Additional working space, depending on protein size and the number of conformations. Ensembles retain per-conformation files and need more storage. |

If these share a volume, add their requirements together. An SSD is recommended for database access. Under WSL, storing the database in the Linux filesystem can improve search performance compared with a Windows-mounted drive.

## Troubleshooting

| Problem | Action |
| --- | --- |
| A prerequisite is missing | Provide the named tool, then rerun the installer. Your administrator can help if system packages are needed. |
| MSMS is not found or verification fails | Use the Linux x86-64 archive from the official release above. Keep it intact and supply `--msms-archive PATH` if needed. |
| Database verification fails | Select the directory containing the exact UniClust30 2018_08 files and both symbolic links. Keep unrelated files and the compressed archive outside it. |
| A download or Julia installation fails | Check the network error and rerun the same installation command. Julia downloads already present are reused. The latest error is in `julia-install/stderr` under the installation directory; earlier diagnostics are kept in `julia-install.previous-*`. |
| A build fails or a shared library is missing | Check the named compiler/library error and the platform notes below. Include this message when requesting support. |
| `dreamm` is not found | Add the launcher directory to PATH. For a custom prefix, the launcher is under its own `bin/`. |
| Text is missing from M5 plots | Make a suitable font, such as DejaVu Sans, available. Full supplies the Julia graphics libraries, but labels still need a discoverable font. |
| Scientific assets cannot be found | Use the full Git clone above. A source ZIP or shallow clone alone does not contain all required assets. |

For calculation errors, see [analysis troubleshooting](USAGE.md#troubleshooting). For installation help, email [achatzig@bioacademy.gr](mailto:achatzig@bioacademy.gr), including the command, error and Linux distribution.

## Other installation options

### Install without prompts

Supply the profile and external paths explicitly. For example:

```sh
./install.sh --profile full \
  --database /data/uniclust30_2018_08 \
  --msms-archive "$HOME/Downloads/msms_i86_64Linux2_2.6.1.tar.gz"
```

Replace `/data/uniclust30_2018_08` with your database directory. To download it instead, replace `--database DIR` with `--database-volume DIR`, where `DIR` is the parent location for the archive and expanded database. A fresh noninteractive install defaults to Basic if `--profile` is omitted.

### Custom locations and cached downloads

Use `--prefix DIR` for the installation and `--config FILE` for its configuration. Choose a new directory owned by your account and keep it private. The installer prints the PATH setting. Use the same options when extending or retrying that installation.

`--reuse-downloads DIR` reuses verified matching archives and downloads anything missing. It does not make a fresh Full installation offline: Julia may still need package and artifact downloads.

### Source ZIP and CLI downloads

The curated source ZIP contains the application and installers but omits the original model and third-party scientific distribution. If using that ZIP, supply a full DREAMM checkout with `--asset-repo DIR`. The normal Git installation discovers these assets automatically. Review the [third-party conditions](THIRD_PARTY_NOTICES.md) before use.

The `.pyz` contains the CLI, not its scientific dependencies or database. It requires an installed and configured DREAMM runtime.

Run `./install.sh --help` for all installation options. Run timeouts and CPU selection are described in [USAGE.md](USAGE.md#longer-analyses-and-repeat-runs).

## Tested platforms

| Environment | Installation notes |
| --- | --- |
| Ubuntu 22.04 under WSL2, x86-64, glibc 2.35 | Basic and Full installation and M1–M5 analyses have been tested. |
| Rocky Linux 9.9, x86-64, glibc 2.34 | Full installation and M1–M5 analyses have been tested. DSSP needs the bzip2 compatibility library name below. |

On Rocky Linux, `bzip2-libs` supplies `libbz2.so.1`, while DSSP requires `libbz2.so.1.0`. Ask your administrator to provide and verify the compatible library name before analyses. The installer does not change system libraries. Administrator instructions are in the [server operations guide](deploy/rocky/README.md#runtime-installation).

Other Linux distributions, other architectures, and native Windows/macOS execution have not been tested for this release.
