# Installation reference

## Install from GitHub

For routine analysis, use the [versioned wheel and Docker launch](installation.md).
Use GitHub source when you intentionally need unreleased changes:

```bash
python3 -m venv oncotracer-env
source oncotracer-env/bin/activate
python -m pip install "git+https://github.com/cfarkas/oncotracer.git@main"
oncotracer launch --samples samples.csv --project my-run --specimen fresh
```

This needs Git, Python 3.10–3.13 and Docker Engine. The `main` branch can change;
record the source commit for reproducibility. Keep the Python environment after
installation. No separate Conda installation is needed for this Docker route.

The sections below cover other installation methods and shared computing environments.

## Choose the installation route

| Goal | Use |
| --- | --- |
| First CNA analysis | [Install the release with Docker](installation.md). |
| CNA and small variants | The pip application plus [managed variant tools](variants_reference.md#conda-and-docker), or the [release Docker image](containers.md#fastq-to-cna-and-variants). |
| HPC CNA analysis | The Singularity/Apptainer section below. |
| Move a project to a remote server | [Headless setup and SSH](headless.md). |

Choose one backend per run. Conda and Poetry install both the core CNA tools and
the shared Illumina variant tools. Caller-specific FFPE/ONT runtimes and models
remain separate. Installing tools, downloading reference/model data, and starting
an analysis are separate steps.

## Requirements

Before installation, provide:

- a Linux x86-64 host for the supplied scientific environments and container images;
- Python 3.10–3.13;
- enough storage for FASTQs, hg38, BAMs, environments, temporary files, and results;
- sufficient **available RAM**, not just installed RAM; see the planning check below;
- one backend: Conda, Docker, or Singularity/Apptainer.

For a first run, [Docker launch](launch.md) is the recommended route. For Conda, [Miniforge installation instructions](https://github.com/conda-forge/miniforge#install) cover installing Conda itself. `oncotracer install --conda` installs OncoTracer's analysis tools after Conda is available.

Use `oncotracer system --path /path/to/project` before
installation, and `oncotracer check --config /path/to/run.yml` before analysis.
They report CPU allowance, available RAM and free disk, including visible container
limits.

For small LP-WGS jobs, **16 GiB available RAM for Illumina or 24 GiB for ONT** is a
conservative starting estimate with 2–4 threads, not a measured minimum or a
guarantee. More threads, larger cohorts, finer bins and optional models need more.
Native analysis uses BWA 0.7.19, not BWA-MEM2; a blanket 80-GiB indexing requirement
does not describe this engine. The [BWA manual](https://bio-bwa.sourceforge.net/bwa.shtml)
describes its separate indexing algorithms. Prebuilt indexes avoid construction,
but must still fit in memory during alignment. Swap is not a substitute for RAM.

Allow at least 120 GiB for the full Docker setup, plus space for reads and results. See the [installation requirements](installation.md#requirements).

The first analysis can take substantially longer because the reference, indexes, packages, and container layers are prepared. If `lpwgs_root/references/samurai_hg38` already exists, OncoTracer treats it as an external, read-only shared reference: every pinned file, index manifest, physical reader lock, and tool identity must validate, and OncoTracer will stop instead of repairing it in place. A plain existing FASTA/index directory is not auto-adopted. When that path is absent, FASTA/index, ichorCNA, and qDNAseq assets go to OncoTracer-owned, content-addressed caches below `lpwgs_root/.oncotracer/reference-cache/`. Later analyses reuse those validated assets even when they use a fresh result directory. Conda channel URLs are retained as informational provenance, but portability validity is based on stable package metadata and the exact indexing-executable SHA-256.

The Docker image includes a parallel downloader for large pinned models and tools.
It resumes interrupted transfers using up to eight connections and verifies each
file's size and SHA-256 before use. If parallel downloading fails, OncoTracer
falls back to its standard resumable downloader. On other backends, it uses
`aria2c` when available; installing it is optional.


## Standalone executable

The standalone executable bundles the OncoTracer application. Keep it in the location from which you installed it.

Normal commands that need bundled scripts verify and reuse a content-addressed cache at `$XDG_CACHE_HOME/oncotracer/<version>/<executable-sha256>/payload` (or `$HOME/.cache` when `XDG_CACHE_HOME` is unset). Each executable digest is isolated, and the exact payload inventory is checked before reuse. `--dry-run` instead uses an automatically removed temporary payload: it does not populate the persistent cache, save installation state, create results or environments, or pull an image/SIF.

Keep the executable, `SHA256SUMS` and `release-provenance.json` from the [release you installed](https://github.com/cfarkas/oncotracer/releases). The provenance file lists its commit and container digest.

## Command available from any directory

A successful `oncotracer install` creates an extra `~/.local/bin/oncotracer`
command when needed and preserves an existing pip-owned command. The extra
launcher binds the Python interpreter and application location used to install
it, so later terminals do not need environment activation. Keep the source and virtual environment for
an editable installation, or the original archive for a standalone installation.
It preserves the directory and arguments supplied by the caller.

If `~/.local/bin` is absent from `PATH`, installation prints the export command
needed for the current terminal. Add that directory to your shell's PATH for
future sessions; the installer does not edit shell startup files.
`--no-launcher` skips global command installation. Installation refuses an
existing foreign or modified command rather than overwriting it. If you already
placed the standalone archive itself at `~/.local/bin/oncotracer`, use
`install --no-launcher` to retain it there.

Normal [uninstall](uninstall.md) also removes the global command when its recorded
application and backend match the removal target. Use
`oncotracer uninstall --global-launcher --yes --purge` to remove only an extra
OncoTracer-owned command. Pip-owned commands are removed by pip instead. Remove
any extra launcher before uninstalling the Python package.

A command or settings publication failure does not undo already prepared analysis
tools. Retry using the original application and target. If an interrupted command
transaction is reported, preserve its printed journal and recovery folder; those
records identify the previous command files and paths needed for recovery.

## Prepare exactly one backend

Installer options are backend-specific. Use `--prefix` for a Conda installation, `--image` for a container image, or `--sif` for an Apptainer or Singularity image file.

The installation choice is saved under the user's OncoTracer configuration directory. You may still override it per run with `--backend`.

### Conda

Install Miniforge or a compatible Conda distribution, then run:

```bash
oncotracer install --conda
oncotracer doctor --backend conda
```

Six isolated, versioned scientific environments are created:

- core alignment, Picard, refinement, CNA notation, and plotting tools;
- qDNAseq with its pinned R 4.1 stack;
- ichorCNA/HMMcopy with its pinned R 4.4 stack;
- the optional CNA classifier/report stack;
- GISTIC2 for the optional recurrence branch;
- shared Illumina variant tools, including bcftools 1.23.1 linked to HTSlib 1.24, samtools, GATK, FreeBayes and Varlociraptor.

Separating the environments avoids incompatible R and compiled-library constraints. The default location is below the user's versioned OncoTracer data directory. Use an explicit shared location when required:

```bash
oncotracer install --conda \
  --prefix /srv/oncotracer/6.3.1/envs

oncotracer doctor --backend conda
```

For a scientific prefix root `B`, the mandatory variant environment lives at
`B-variants/variants`. It is installed and checked by the same command.
Its verified prefix is saved in the installation settings and selected by managed
Illumina setup and runs, even if an older configuration names an unrelated Conda
environment. The replacement is reported before analysis. The optional `ffperase`
and `strelka2` environments are created separately; see
[variant installation commands](variants_reference.md#conda-and-docker).
Existing ANNOVAR software and databases are also separate. Setup resource
autodetection inspects these installations without installing them. Approved
public model/resource downloads occur only when Run starts.

Use `--force` only when deliberately rebuilding managed prefixes. Compatible,
authenticated scientific environments are reused during application upgrades.

The prefix parent must be absent, empty, or already owned by this OncoTracer
installer. OncoTracer never adopts a populated Conda directory or an unmarked
fixed child (`core`, `qdnaseq`, `ichorcna`, `classifier`, `gistic`, or the
optional Poetry runtime). Strict markers bind each managed path to an install
ID, environment definition, exact file inventory, and OncoTracer source
identity. Creation and updates run under an ownership-checked lock. For an
owned replacement, OncoTracer journals the operation, moves only the verified
old child to a same-filesystem backup, and creates the new Conda or Poetry
environment directly at its final canonical prefix. Semantic probes and the
exact inventory must pass there before commit; interruption restores the prior
child. An unsealed tree left by SIGKILL is moved to a reported sibling
`oncotracer-preserved` path rather than deleted. Shared runtime locks keep an
installer from replacing a prefix while an analysis is consuming it. `--force`
applies only to an intact owned installation and refuses prefixes used by
active processes. Unrelated siblings under an owned prefix parent are preserved.

### Docker

Install Docker Engine and ensure the current user can access the daemon:

```bash
docker info
oncotracer install --docker
oncotracer doctor --backend docker
```

The default installer pulls `carlosfarkas/oncotracer:6.3.1`, validates its tools and saves the image reference. It does not install Docker, alter daemon settings, or request administrator privileges silently.

Run an analysis with:

```bash
oncotracer run --backend docker \
  --config /absolute/path/project/config/illumina.auto.yml
```

All paths in the YAML should be absolute. OncoTracer derives the required project mounts from the configuration.

To choose a specific image, pass its tag or digest to the installer. The later commands reuse the saved image:

```bash
oncotracer install --docker --image carlosfarkas/oncotracer:6.3.1
oncotracer doctor --backend docker
oncotracer run --backend docker \
  --config /absolute/path/project/config/run.yml
```

Create that variant-enabled YAML with the [browser or terminal variant guide](variants.md).
Installing an image alone does not enable variants. Automatic model preparation
also requires the profile/license choices documented there.

### Singularity or Apptainer

Install Apptainer or SingularityCE, then run:

```bash
oncotracer install --singularity
oncotracer doctor --backend singularity
```

Apptainer is preferred when both commands are present. The native v2 image is converted to a reusable SIF below the user's OncoTracer data directory.

Choose a shared SIF path when needed:

```bash
oncotracer install --singularity \
  --sif /srv/oncotracer/images/oncotracer-6.3.1.sif

oncotracer run --backend singularity \
  --config /absolute/path/project/config/illumina.auto.yml
```

The first installation requires an absent SIF destination. OncoTracer writes a
strict `.oncotracer.json` sidecar that binds the canonical path, source image,
SIF SHA-256, install ID, and OncoTracer source identity. Reuse rechecks the
sidecar and bytes, then verifies the native `doctor` and container provenance
inside the image.
`--force` is accepted only for an owned pair: a new image is pulled to a
same-directory transaction, verified before publication, and atomically
swapped with rollback protection. Existing unowned files, symlinks,
hard-linked files, malformed sidecars, and active images fail closed without
being removed.

After any committed Conda, Poetry, or SIF transaction, OncoTracer retains the
authenticated rollback tree and its journal instead of deleting either one.
They are reported on standard error and stored beside the installation target:

```text
.<target>.oncotracer-<kind>-txn-<transaction-id>.oncotracer-retained
.oncotracer-<kind>-retained-journal-<transaction-id>-<target-binding>.json
```

These transaction-ID-bound paths are ignored by later installs, so an
interrupted journal-retention step can be resumed and a new install can proceed
without overwriting earlier evidence. OncoTracer never automatically removes
retained rollback or audit material. An administrator may archive or remove an
exact reported path only after inspecting it and confirming that no OncoTracer
install is running; never use a wildcard cleanup command.

Failed publications use the same rule: after restoring the prior target,
OncoTracer writes a durable `rolled_back` journal, seals the exact rollback
inventory, and retains both records. A later invocation can resume between any
of those steps without overwriting earlier evidence.

## Verify provenance and health

Run these checks after installation or an ownership-verified replacement.
Managed Conda and Poetry prefixes are canonical-path-bound and must not be moved:

```bash
oncotracer --version
oncotracer provenance --json
oncotracer doctor --backend conda
```

For Docker or Singularity, substitute the selected backend. `doctor` performs semantic probes rather than checking only whether file names exist.

## First analysis checklist

Before a large analysis:

1. Run [QuickStart 1](quick_start.md) through the chosen backend.
2. Confirm that the result summary reports `engine=native` and `nextflow_used=false`.
3. Confirm that `.oncotracer-native/trace.tsv` is present.
4. Place the project and reference cache on storage visible to the backend.
5. Keep the installation and release provenance files with the study record.
