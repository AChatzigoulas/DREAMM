# Install DREAMM on Linux

This guide installs DREAMM v1.1.2 for local analyses. To use DREAMM without installing software, visit the [webserver](https://dreamm.ni4os.eu/).

## Choose Basic or Full

| Bundle | Use it for |
| --- | --- |
| **Basic** | Predicting membrane-penetrating residues with M1/M2. |
| **Full** | Everything in Basic, plus pocket analysis with M3/M4 and ExProSE generation with M5. Includes P2Rank, spreadsheet exports and Julia/ExProSE, even if you only use M3/M4. |

Both installations use the same membrane predictor. You can upgrade Basic to Full later.

Review the [third-party licence conditions](THIRD_PARTY_NOTICES.md) before installation, particularly those for MoleculeKit and MSMS.

## Before you start

You need:

- **64-bit (x86-64) Linux.** See the [platform notes](#tested-platforms) below.
- **Python 3.9 or later**, available as `python3`, plus **Git, GCC, G++, make and tar**. If these are already installed, you can proceed. DREAMM installs the scientific software, including its own Python and Java.
- **An internet connection during installation.**
- **The MSMS archive and database location** below, with sufficient [disk space](#disk-space).

If tools are missing, use your distribution's packages or ask your administrator. For example, on Debian/Ubuntu with administrative access and Python 3.9 or later available:

```sh
sudo apt update
sudo apt install python3 git build-essential tar ca-certificates
```

Run DREAMM's installer as your own user, without `sudo`.

### Obtain MSMS

Download `msms_i86_64Linux2_2.6.1.tar.gz` from the **[official MSMS 2.6.1 release](https://github.com/sannerlab/downloads/releases/tag/msms-2.6.1)**. Review the [vendor's licence](https://sannerlab.github.io/software/msms/license.html) before use.

Save the archive in `~/Downloads/` without extracting it. DREAMM will find it there or ask for its location. The installer verifies it automatically. Both Basic and Full require MSMS.

### Choose the database location

DREAMM requires **UniClust30 2018_08 in HH-suite format** for sequence Conservation. Use this exact release rather than another UniClust database.

- **Already installed:** select the directory containing files such as `uniclust30_2018_08_a3m.ffdata`. DREAMM verifies and uses it in place.
- **New download:** choose a directory on a volume with at least **124 GiB free** and support for symbolic links. The installer downloads, extracts and verifies the database for you.

The database may be stored separately from DREAMM. Keep its files and links together.

## Install and run your first prediction

Download DREAMM using these commands:

```sh
git clone --branch v1.1.2 https://github.com/AChatzigoulas/DREAMM.git
cd DREAMM
./install.sh
```

For a fresh installation, the installer asks:

1. **Basic or Full:** press Enter for Basic, or type `full` for all five modes.
2. **MSMS location:** if the archive was not found automatically, enter its path.
3. **Database location:** enter the existing database directory, or press Enter and provide a location for downloading it.

The installer downloads and sets up the remaining software. After it finishes, run:

```sh
export PATH="$HOME/.local/bin:$PATH"
dreamm --version
```

To make `dreamm` available in future terminals, add the `export` line to your shell startup file, such as `~/.bashrc` for Bash. Then run the included example from the DREAMM directory:

```sh
dreamm run --mode M2 -i examples/1rlw/source.pdb
```

The command prints the results directory. Open `exports/membrane.csv` for the predictions, or extract `exports/DREAMM-results.zip` for the complete results. See the [input and results guide](USAGE.md) for M1–M5 commands and interpretation.

The default installation is `~/.local/share/dreamm`, with its launcher in `~/.local/bin`. To upgrade Basic to Full, return to the same checkout and run:

```sh
./install.sh --profile full
```

The existing database and installed software are reused. For a custom installation, include the same location options you used initially.

## Disk space

| Component | Space to provide |
| --- | --- |
| Existing UniClust30 | **86.38 GiB occupied**. The installer uses the existing database without making another copy. |
| New download and extraction | **At least 124 GiB free** on the database drive. This covers the archive, expanded database and 12 GiB left free. The compressed archive is retained. |
| Extraction from a complete cached archive | **At least 99 GiB additional free** for extraction and the 12 GiB reserve. |
| DREAMM installation | **6 GiB free** for a new installation or when adding missing software, such as upgrading Basic to Full. |
| Analyses and results | Additional working space, depending on protein size and the number of conformations. Ensembles retain per-conformation files and need more storage. |

If these share a drive, add their requirements together. An SSD is recommended for database access. Under WSL, storing the database in the Linux filesystem can improve search performance compared with a Windows-mounted drive.

## Troubleshooting

| Problem | Action |
| --- | --- |
| A prerequisite is missing | Provide the named tool, then rerun the installer. Your administrator can help if system packages are needed. |
| MSMS is not found or verification fails | Use the Linux x86-64 archive from the official release above. Keep it intact and supply `--msms-archive PATH` if needed. |
| Database verification fails | Select the directory containing the exact UniClust30 2018_08 files and both symbolic links. Keep unrelated files and the compressed archive outside it. |
| A download or Julia installation fails | Check the network error and rerun the same installation command. Julia downloads already present are reused. If the problem persists, include the error from `julia-install/stderr` in your support request. |
| A build fails or a shared library is missing | Check the named compiler/library error and the platform notes below. Include this message when requesting support. |
| `dreamm` is not found | Use the `export PATH=...` command shown above or printed by the installer. A custom installation places `dreamm` in its own `bin/` directory. |
| Text is missing from M5 plots | Check that a font such as DejaVu Sans is installed. |
| Scientific assets cannot be found | Use the Git download commands above to obtain all required scientific files. |

For calculation errors, see [analysis troubleshooting](USAGE.md#troubleshooting). For installation help, email [achatzig@bioacademy.gr](mailto:achatzig@bioacademy.gr), including the command, error and Linux distribution.

## Other installation options

### Install without prompts

Select Basic or Full and provide the database and MSMS locations. For example:

```sh
./install.sh --profile full \
  --database /data/uniclust30_2018_08 \
  --msms-archive "$HOME/Downloads/msms_i86_64Linux2_2.6.1.tar.gz"
```

Replace `/data/uniclust30_2018_08` with your database directory. To download it instead, replace `--database DIR` with `--database-volume DIR`, where `DIR` is where you want to store the archive and database. Without prompts, a new installation defaults to Basic if `--profile` is omitted.

### Custom locations and cached downloads

Use `--prefix DIR` to choose another installation folder. Let the installer create the folder; an existing folder must be owned by your account and accessible only to you. For a second installation, also choose a separate settings file with `--config FILE`. Use the same location options when upgrading or retrying.

`--reuse-downloads DIR` uses previously downloaded archives and downloads anything missing. Keep an internet connection available for Full installation, because Julia may need additional downloads.

### Source ZIP and CLI downloads

The source ZIP contains the application and installers, but not all required model and scientific software files. To install from it, use `--asset-repo DIR`, where `DIR` is a DREAMM folder downloaded with the Git commands above. Installing directly from that Git download is simpler.

The `.pyz` contains the command-line program. Install DREAMM with `./install.sh` first so the required scientific software and database are available.

Run `./install.sh --help` for all installation options. Run timeouts and CPU selection are described in [USAGE.md](USAGE.md#longer-analyses-and-repeat-runs).

## Tested platforms

| Environment | Installation notes |
| --- | --- |
| Ubuntu 22.04 under WSL2, 64-bit | Basic and Full installation and M1–M5 analyses have been tested. |
| Rocky Linux 9.9, 64-bit | Full installation and M1–M5 analyses have been tested. See the DSSP library note below. |

DREAMM requires a Linux system using glibc. On Rocky Linux, DSSP also requires `libbz2.so.1.0`. If this library is missing, ask your administrator to follow the [DSSP library instructions](deploy/rocky/README.md#runtime-installation).

Other Linux distributions, other architectures, and native Windows/macOS execution have not been tested for this release.
