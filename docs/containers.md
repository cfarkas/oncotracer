# Execution backends

All backends use the same native stage graph, flat YAML, result directory layout, and audit records. The backend changes how the scientific programs are supplied; it does not select a different analysis pipeline.

Use the YAML you already created with [setup](setup.md) or [batch setup](auto_params.md).
Choose **one** backend below. The examples assume batch setup's
`project/config/illumina.auto.yml`; substitute `my-study/config/run.yml` if you
used guided setup. Install once, run `check`, then use the matching run command.
Every `run` example works from a terminal without a browser. For unattended setup
and SSH access, see [terminal and headless servers](headless.md).

| Backend | Install command | Primary use |
| --- | --- | --- |
| Conda | `oncotracer install --conda` | Native workstation/server execution |
| Docker | `oncotracer install --docker` | Reproducible container execution |
| Singularity/Apptainer | `oncotracer install --singularity` | HPC execution with a reusable SIF |
| Poetry | `./oncotracer install --poetry` | Launcher development; scientific programs use isolated Conda prefixes, including verified variant tools |

The five core Conda groups are `core`, `qdnaseq`, `ichorcna`, `classifier`, and `gistic`. Conda and Poetry installation also create and verify one managed Illumina `variants` environment. Variant-enabled images include isolated `variants` and `ffperase` environments plus the legacy `strelka2` runtime.

## Which analyses does each backend support?

| Analysis | Conda / host / Poetry | Release Docker image | Singularity / Apptainer backend |
| --- | --- | --- | --- |
| CNA and optional CNA reports | Yes | Yes | Yes |
| CNA plus small variants | With the requested optional tools | Yes, build the current variant image below | Not supported |
| ONT methylation | With separate compatible tools/models | Not supported | Not supported |
| Existing BAMs, variants only | Direct `oncotracer variants` command | Explicit container command in the [variant reference](variants_reference.md#conda-and-docker) | No integrated route |

An existing caller-specific SIF can supply ClairS-TO or FFPERASE on the host.
That is different from selecting Singularity for the complete OncoTracer pipeline.
Installation and `doctor` verify the shared variant toolchain as well as CNA tools.
Selected caller-specific resources and models also have their own preflight.

## Conda

```bash
oncotracer install --conda
oncotracer doctor --backend conda
oncotracer check --config "$PWD/project/config/illumina.auto.yml"

oncotracer run \
  --backend conda \
  --config "$PWD/project/config/illumina.auto.yml"
```

The installer creates or updates isolated versioned prefixes. qDNAseq and
ichorCNA are separated because their R stacks are incompatible. The classifier
and GISTIC2 also remain isolated. A prefix parent must be absent, empty, or
carry the exact OncoTracer ownership marker; populated unowned paths and
unmarked fixed children are never adopted. Updates are journaled under an
ownership-checked lock: the verified prior child is backed up and its
replacement is created directly at the final prefix, then semantically probed
and exactly inventoried. Unrelated siblings are preserved, and active managed
prefixes are refused.

`oncotracer doctor --backend conda` uses exact prefix executables and semantic tool/package probes rather than relying on a login shell's `PATH`.

Use an alternate prefix parent when local policy requires it:

```bash
oncotracer install --conda \
  --prefix "/large/storage/oncotracer-v2-envs"
```

## Docker

### FASTQ to CNA and variants

The current Linux x86-64 image is
`carlosfarkas/oncotracer:8.0.0`. It includes the complete
Illumina GLIMPSE2 workflow, FFPE repairs, ONT callers, MARLIN and Modkit
runtimes. Licensed Sturgeon and Dorado resources are prepared privately. `oncotracer install --docker` selects this image by default.

Install and check the release image. Add small variants by selecting them in the browser or by using `oncotracer setup --backend docker --variants`. [Variant inputs and options](variants.md#run-cna-and-variants-with-docker)

### Versioned release

Run a saved project with the release image:

```bash
oncotracer install --docker
oncotracer doctor --backend docker
oncotracer check --config "$PWD/project/config/illumina.auto.yml"

oncotracer run \
  --backend docker \
  --config "$PWD/project/config/illumina.auto.yml"
```

For variant-enabled runs, the CLI reads the YAML and binds the configuration, FASTQs, reference and external resources at their existing absolute paths. Inputs and supplied resources are read-only; output and reference-cache locations are writable. Host tool environments are not mounted over the image environments.

Docker runs as the invoking `UID:GID` so result ownership remains with the user. Docker daemon access is privileged; follow institutional policy instead of adding undocumented administrator workarounds.

Select a local image tag or immutable registry digest:

```bash
oncotracer run \
  --backend docker \
  --image carlosfarkas/oncotracer:8.0.0 \
  --config "$PWD/project/config/illumina.auto.yml"
```

The browser's **Docker image tag or digest** field and `setup --image` save the
selection as `docker_image` in the project YAML. `setup --project PROJECT --run`
also reuses the saved `execution_backend`. For `run --backend docker`, an explicit
`--image` takes precedence over `docker_image`, then the installed/default image.
A local tag can therefore be tested without replacing the configured release.

Docker supports CNA with optional [small-variant calling](variants.md#run-cna-and-variants-with-docker)
from Illumina or ONT FASTQs. The updated Dockerfile bundles native Clair3 v1.2.0 and ClairS-TO v0.4.4 alongside
the Illumina callers. Requested callers must be native tools in the chosen image;
a container preflight checks them before alignment. Docker does not nest
ClairS-TO or FFPERASE SIF execution. External source/model folders and existing
ANNOVAR databases remain host resources and are mounted read-only. Browser setup
hides host prefix and SIF fields when Docker is selected. Docker also supports [managed methylation](launch.md). The full Singularity
backend with small variants remains unsupported.

For direct Compose inspection:

```bash
ONCOTRACER_PROJECT_DIR="$PWD/project" \
  docker compose run --rm oncotracer --version
```

The ordinary CLI route is preferred for analyses because it derives mounts from the YAML.

## Singularity or Apptainer

```bash
oncotracer install --singularity
oncotracer doctor --backend singularity
oncotracer check --config "$PWD/project/config/illumina.auto.yml"

oncotracer run \
  --backend singularity \
  --config "$PWD/project/config/illumina.auto.yml"
```

Apptainer is preferred when both executables are present. The installer pulls the same native image into a local SIF and records its path in the OncoTracer configuration. The runner uses `--cleanenv` and explicit binds derived from YAML paths.

The SIF and its strict `.oncotracer.json` ownership sidecar form one managed
pair. Reuse verifies the canonical path, image reference, source identity, file
SHA-256, container provenance, and native host doctor. `--force` never unlinks
an existing file first: it stages and verifies a sibling candidate, then
atomically publishes it with a rollback journal. Unowned, malformed, symlinked,
hard-linked, or active destinations are preserved and rejected.

Choose an explicit SIF location:

```bash
oncotracer install --singularity \
  --sif "/large/storage/containers/oncotracer-8.0.0.sif"
```

Use Singularity or Apptainer for copy-number analysis. For integrated small variants use Docker or Conda.

Or override it for one run:

```bash
oncotracer run \
  --backend singularity \
  --sif "/large/storage/containers/oncotracer-8.0.0.sif" \
  --config "$PWD/project/config/illumina.auto.yml"
```

## Paths and mounts

Use absolute paths in YAML, especially for Docker and HPC systems:

```yaml
lpwgs_root: /data/studies/cohort_a
outdir: /data/studies/cohort_a/results/run_01
illumina_samplesheet: /data/studies/cohort_a/config/illumina.samplesheet.csv
pathology_csv: /data/studies/cohort_a/input/pathology.csv
```

Keep all configured files under storage visible to the backend. Avoid symlinks whose targets are outside mounted roots.

## Image and source identity

```bash
oncotracer provenance --json
oncotracer doctor --backend docker
```

Record the image used for an analysis:

```bash
docker run --rm carlosfarkas/oncotracer:8.0.0 provenance --json
oncotracer doctor --backend docker \
  --image carlosfarkas/oncotracer:8.0.0
docker image inspect --format '{{json .RepoDigests}}' \
  carlosfarkas/oncotracer:8.0.0
```

Record the digest you used with the study. `doctor` here checks core tools;
variant setup/preflight checks the requested caller resources separately.

The release file `release-provenance.json` lists the container digest and source commit to cite.

## Backend-independent QuickStarts

Download the reads and create the configurations using the ordinary `setup`
commands in [QuickStart 1](quick_start.md) or [QuickStart 2](public_cohort.md).
After `check` succeeds, select your installed backend with `--backend`:

```bash
cd /path/to/my/analyses_dir/

oncotracer run --backend docker \
  --config "$PWD/oncotracer-quickstart1/illumina/config/run.yml"
oncotracer run --backend docker \
  --config "$PWD/oncotracer-quickstart1/ont/config/run.yml"

oncotracer run --backend singularity \
  --config "$PWD/oncotracer-quickstart2/analysis/config/run.yml"
```

The scientific settings remain the same across supported backends. Setup also records the selected execution backend and optional Docker image. All absolute input paths must remain available; use the tool and container options supported by the selected backend.

## Mixed ONT methylation cohorts

Docker can select the methylation classifier for each tissue. Supply `methylation_classifier: tissue` and a TSV `methylation_sample_metadata` with one row per selected sample: `sample`, `tissue`, `pod5` for Rockfish, or `sample`, `tissue`, `modbam` when explicitly selecting Modkit. MARLIN is assigned to peripheral blood/PBMC/marrow; Sturgeon to CNS. Unknown and other tissues remain unassigned. Explicitly configured external model files and executable environments are mounted read-only. Their hashes and any existing license acknowledgement are still checked inside the container. The image includes MARLIN, Modkit and classifier dependencies. Sturgeon remains a private licensed installation. New projects can use [launch](launch.md) to prepare the paths automatically; advanced explicit resources remain supported.

The automatic multi-sample cohort figure is written to `09_cohort_figure/` with source tables, legend and checksums. Single-sample runs skip this figure.
