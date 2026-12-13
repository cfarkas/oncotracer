# Methylation resource and processing reference

OncoTracer uses Rockfish by default. [Launch with Docker](../launch.md) prepares the
pinned tools and models without manual path entry. The image supplies Rockfish,
MARLIN, Modkit and classifier dependencies. Dorado and Sturgeon are prepared in
a private cache; Sturgeon requires acknowledgement of its upstream license.

The reference below documents advanced external resources and the explicit
Dorado/Modkit route. Select `--methylation-caller modkit` for those examples.

For the short workflow and an explanation of flags and paths, start with the [methylation guide](methylation.md). This reference covers local resources and manual BAM or POD5 configuration.

## Obtain the optional resources

For a Conda/host installation or custom resources, install these separately.
Docker launch performs the supported preparation automatically:

| Resource | Official source | Path to give OncoTracer |
| --- | --- | --- |
| Dorado | [ONT Dorado releases](https://github.com/nanoporetech/dorado/releases) | The `dorado` executable; not `dorado_basecall_server` |
| Modkit | [ONT Modkit releases](https://github.com/nanoporetech/modkit/releases) | The `modkit` executable |
| samtools | [samtools installation](https://www.htslib.org/download/) | The `samtools` executable |
| MARLIN | [MARLIN installation and model download](https://github.com/hovestadt/MARLIN#installation) | Rscript/Python in the MARLIN environment and the files below |
| Sturgeon | [Sturgeon installation and model instructions](https://github.com/UMCUGenetics/sturgeon) | Its executable, model archive, and hg38 probe BED |

MARLIN's files are `marlin_v1.model.hdf5`, `marlin_v1.features.RData`, `marlin_v1.class_annotations.xlsx`, and `marlin_v1.probes_hg38.bed.gz` in `MARLIN_realtime/files/`. Obtain the model through the upstream download link. Decompress the hg38 probe file to `.bed` before supplying it to OncoTracer; do not use the hg19 or t2t probe file with the hg38 alignment route.

MARLIN needs compatible R/Keras and Python/TensorFlow packages. `marlin_rscript` and `marlin_python` must point to that environment, not an unrelated system installation. `oncotracer setup` collects these paths and records hashes; `--resources` can reuse them for another project. A locally computed hash records the file you chose; it does not authenticate the file's upstream origin.

OncoTracer can run an optional methylation branch for Oxford Nanopore Technologies (ONT) analyses. Choose Sturgeon for a CNS-tumor research classifier or MARLIN for a leukemia research classifier. OncoTracer does not infer the disease type. Browser setup assigns each sample explicitly and can run both classifiers in one project. Sample-table launch routes mixed cohorts using the tissue column.

This branch is research-only. A methylation class is not a diagnosis and must be reviewed with morphology, immunophenotyping, cytogenetics, validated molecular assays, and the assay-specific quality controls.

## Sturgeon pretrained model setup

Sturgeon and its pretrained models are developed by the
[UMC Utrecht Sturgeon team](https://github.com/UMCUGenetics/sturgeon).
When using them, cite [Vermeulen, Pagès-Gallego, Kester et al., Nature (2023)](https://doi.org/10.1038/s41586-023-06615-2)
and record the model and probe checksums from your run.

In either ordinary methylation setup or the post-ONT CpG page, select **Sturgeon**.
Read the linked [upstream license](https://github.com/UMCUGenetics/sturgeon/blob/main/LICENSE)
and check the acknowledgement only if you accept the terms for your intended use.
Click **Download / verify Sturgeon general model**. OncoTracer downloads the
general CNS model directly from the upstream link and hg38 probes from the pinned
Sturgeon interface revision. It fills in both paths; **Save/check** still validates
all required tools and inputs before **Run** is enabled. Preparing a model does not start analysis. With per-sample assignments, both assigned groups run after you choose Run.

The model, probe table, license text, acknowledgement time and SHA-256 receipts
are kept under `~/.local/share/oncotracer/models/sturgeon` (or `$XDG_DATA_HOME`).
Later requests verify these files before reuse. An observed download hash records
the received file; it is not a publisher-supplied signature. OncoTracer does not
bundle or sublicense the Sturgeon model. For this advanced host workflow, install the Sturgeon executable, Dorado and
Modkit separately. Docker launch instead prepares the private software cache
and uses its bundled dependencies.

For terminal setup, use `--sturgeon-model general` with `--classifier sturgeon`.
Interactive terminal setup asks for acknowledgement; unattended setup additionally
requires `--accept-sturgeon-license`. Supplying an existing model ZIP and probe BED
remains supported. A checkbox or flag is not a substitute for obtaining any
permission required by the upstream terms.

## What the branch does

```text
explicit POD5 directory + selected barcode FASTQ read IDs
  -> Dorado hg38 basecalling with an explicit 5mCG/5hmCG model
  -> one aligned modBAM, then one read-ID-filtered modBAM per sample
  -> classifier-specific reference-CpG extraction and unique-probe aggregation
  -> stop this sample's methylation branch if zero covered classifier probes
  -> Sturgeon (CNS) or MARLIN (leukemia) classification
```

With an existing modified-base BAM, OncoTracer selects the sample read IDs and
realigns them to hg38 on CPU, then follows the same Modkit/classifier steps.
The BAM route reuses the modification calls and skips basecalling.

Methylation starts before the CNA branch. The two outcomes are independent:

- if methylation fails or has no covered CpG calls, CNA still runs;
- if CNA fails, a completed methylation result remains available;
- the final summary records both statuses and returns nonzero when a requested branch is incomplete.

No classifier is launched for a sample with zero covered CpG calls. Its status is `no_cpg_modifications`, not a fabricated negative classification.

## What you must provide

The POD5 route requires an explicit non-empty POD5 directory:

```text
--pod5-dir /absolute/path/to/pod5_pass
```

OncoTracer also accepts `--modbam PATH` or `methylation_modbam: PATH` instead. PATH may be one completed BAM or a directory of batches. These BAMs must contain MM/ML modification tags. OncoTracer selects matching primary reads, then aligns them to its hg38 reference on CPU, preserving the existing base/modification calls. No POD5 or Dorado basecalling-model directories are required for this route. Do not combine both input types in the same configuration.

OncoTracer never searches the server for POD5 data. It rejects symlinks anywhere in the explicit POD5 tree, rejects empty POD5 files, and requires at least one regular non-empty `.pod5` file. The POD5 data must correspond to the read IDs in the selected `ont_folder` barcode FASTQs; those FASTQs define the sample-to-read mapping.

Also provide:

- an hg38 FASTA through the normal OncoTracer reference route;
- a local Dorado executable;
- a local Modkit executable;
- an explicit Dorado basecalling-model directory (POD5 route only);
- an explicit, compatible Dorado 5mCG/5hmCG model directory (POD5 route only);
- classifier-specific executable/model/probe resources and exact SHA-256 values.

For manually managed resources, supply paths explicitly; executable names can resolve from `PATH`. Docker launch downloads pinned assets automatically and records their checksums. Methylation outputs go below `<outdir>/07_methylation/`; reference preparation uses the configured reference cache. The branch never indexes or modifies the source POD5/FASTQ directories.

## Backend restriction

Use Docker for managed preparation, or host, Conda and Poetry with explicit executable/resource paths. Docker bundles permitted software and mounts private licensed resources read-only. Singularity/Apptainer methylation remains unsupported.

## CNS example: Sturgeon

Start with `project/config/ont.manual.yml` from the [manual ONT example](ont.md#manual-yaml). Add the fields below to that file, replacing paths and hashes with local values. These are additions, not a complete run configuration. Read [validation](#validate-before-running) before executing; classifier hashes are required. Choose a new `outdir` for each classifier/input alternative.

```yaml
methylation_dorado_executable: /opt/ont/dorado/bin/dorado
methylation_modkit_executable: /opt/ont/modkit/bin/modkit
methylation_samtools_executable: /usr/bin/samtools
methylation_dorado_model: /opt/ont/models/dna_r10.4.1_e8.2_400bps_sup
methylation_dorado_model_sha256: replace_with_model_tree_sha256
methylation_dorado_modbase_model: /opt/ont/models/dna_r10.4.1_e8.2_400bps_sup_5mCG_5hmCG
methylation_dorado_modbase_model_sha256: replace_with_modbase_model_tree_sha256

sturgeon_interface_contract_commit: 4c742ddea49b0077a8f8ff3d99daafb238d00706
sturgeon_license_acknowledged: true
sturgeon_executable: /opt/sturgeon/bin/sturgeon
sturgeon_model: /opt/sturgeon/models/general.zip
sturgeon_model_sha256: replace_with_64_character_sha256
sturgeon_probes: /opt/sturgeon/probes/probes_hg38.bed
sturgeon_probes_sha256: replace_with_64_character_sha256
```

Then run:

```bash
cd /path/to/my/analyses_dir/

oncotracer run --methylation-caller modkit \
  --backend conda \
  --config "$PWD/project/config/ont.manual.yml" \
  --methylation \
  --sturgeon \
  --pod5-dir /absolute/path/to/pod5_pass \
  --gpu
```

Sturgeon is not distributed by OncoTracer. The pinned commit above identifies the upstream interface this adapter was developed against; it does **not** authenticate the source of the separately installed Sturgeon package. OncoTracer records the explicit external launcher path and SHA-256 and marks its installed source as unauthenticated. The user must separately obtain, install, and accept the applicable Sturgeon license. `sturgeon_license_acknowledged: true` is an explicit user attestation; it does not grant or replace that license.

## Leukemia example: MARLIN

Use the same Dorado/Modkit fields and add:

```yaml
marlin_interface_contract_commit: 37c9836cc325ff2edccbdff06736604163db2c15
marlin_rscript: /opt/marlin/bin/Rscript
marlin_python: /opt/marlin/bin/python
marlin_model: /opt/marlin/assets/marlin_v1.model.hdf5
marlin_model_sha256: replace_with_64_character_sha256
marlin_features: /opt/marlin/assets/marlin_v1.features.RData
marlin_features_sha256: replace_with_64_character_sha256
marlin_class_annotations: /opt/marlin/assets/marlin_v1.class_annotations.xlsx
marlin_class_annotations_sha256: replace_with_64_character_sha256
marlin_probe_bed: /opt/marlin/assets/marlin_v1.probes_hg38.bed
marlin_probe_bed_sha256: replace_with_64_character_sha256
```

Then run:

```bash
cd /path/to/my/analyses_dir/

oncotracer run --methylation-caller modkit \
  --backend conda \
  --config "$PWD/project/config/ont.manual.yml" \
  --methylation \
  --marlin \
  --pod5-dir /absolute/path/to/pod5_pass \
  --gpu
```

### MARLIN with existing modified-base BAMs

Use the same ONT sample mapping and MARLIN resource fields. Keep the Dorado
executable for alignment; its basecalling/model directories are unnecessary.
Remove any `methylation_pod5_dir` setting so only one input type is selected.
With a new `outdir`, run:

```bash
cd /path/to/my/analyses_dir/
oncotracer run --backend conda \
  --config "$PWD/project/config/ont.manual.yml" \
  --methylation --methylation-caller modkit --marlin --modbam /absolute/path/to/bam_pass --cpu
```

The explicit Python must already provide `h5py`, NumPy, and TensorFlow. OncoTracer disables reticulate's managed environments and offline-locks its cache, so a missing dependency fails before POD5 basecalling instead of triggering a download. The native adapter preserves the preprocessing defined by the supported MARLIN interface commit: per-probe beta is modified coverage divided by valid coverage; model features are ordered exactly, binarized at beta `0.5`, and uncovered features remain zero. OncoTracer does not alter classifier thresholds.

The adapted MARLIN preprocessing code retains its upstream MIT terms; the complete copyright and permission notice is shipped in the executable payload as `bin/scripts/MARLIN-MIT-LICENSE.txt`.

## GPU behavior

`--gpu` reserves one NVIDIA GPU for Dorado modified-base basecalling or MARLIN inference. Dorado uses a bounded batch size; MARLIN requires a CUDA-compatible external R/Keras environment. Modkit and Sturgeon remain on CPU. See [GPU setup and memory limits](../gpu.md).

Without a GPU request in the flags or YAML, Dorado is forced to `cpu`, MARLIN receives no visible GPU, and all methylation tools run without GPU access. Use `--cpu` to override `methylation_gpu: true` in an existing YAML. The selected device and executable hashes are written to methylation provenance.

Use `--methylation-only` or `methylation_only: true` to skip the CNA branch. `setup --analysis methylation` saves this setting automatically. The summary then reports `cna_status: not_requested`.

## Validate before running

Compute exact file hashes with:

```bash
sha256sum \
  /absolute/path/to/classifier-model \
  /absolute/path/to/classifier-probes
```

Dorado model directories use an OncoTracer tree digest over sorted relative paths and file contents. Omit the two optional Dorado expected-tree hash fields on the first dry-run, copy the reported `asset_sha256` values from the JSON plan, then place those exact values in the YAML for the real run.

Run a side-effect-free validation first:

```bash
cd /path/to/my/analyses_dir/

oncotracer run --methylation-caller modkit \
  --backend conda \
  --config "$PWD/project/config/ont.manual.yml" \
  --methylation \
  --sturgeon \
  --pod5-dir /absolute/path/to/pod5_pass \
  --gpu \
  --dry-run
```

The dry-run scans and hashes only the explicitly supplied inputs, prints the methylation-before-CNA plan, and creates no output, environment, image, model, or persistent configuration.

## Resume and force

Repeat the identical command to reuse content-matched Dorado, Modkit, and classifier outputs. Read-ID manifests are written deterministically so their timestamps remain stable when content is unchanged.

Use `--force` only to deliberately invalidate these outputs. For a different POD5 set, model, classifier, reference, or biological analysis, use a new `outdir`.

## Output and status files

```text
07_methylation/
├── read_ids/
├── modbam/
├── bedmethyl/
├── sturgeon/ or marlin/
├── logs/
├── sample_status/
├── methylation_status.json
└── methylation_provenance.json
```

`methylation_status.json` reports each sample as `complete`, `no_cpg_modifications`, `no_classifier_probes` (MARLIN), or `failed`. `methylation_provenance.json` records the explicit POD5 or BAM inventory digest, device choice, supported classifier interface commit, external-runtime disclosure, executable SHA-256 values, resource SHA-256 values, and final status. The interface commit is not an assertion about the installed external package's source. Review these files before interpreting any prediction.

OncoTracer excludes secondary and supplementary alignments before Modkit conversion: these may lack MM tags and must not be double-counted. Pileup uses explicit sampling settings. MARLIN probe overlap is checked before prediction; zero overlap produces `no_classifier_probes` with `covered_classifier_probes: 0`.

## Reproduce existing hg38 CpG calls

Set `methylation_modbam_alignment: preserve` to reuse existing hg38 coordinates
from an MM/ML-tagged BAM. OncoTracer still selects the exact FASTQ read IDs,
rejects duplicate primary records and checks the BAM reference dictionary against
the supplied FASTA. This option requires no Dorado executable. The default,
`realign`, continues to realign existing calls on CPU. Record the chosen policy:
changing alignments can change the measured probes and classifier scores.

MARLIN now piles up reference CpGs at its exact probe coordinates, combines
5mC/5hmC counts and aggregates both strand annotations into **one row per probe
ID**. Each beta is total modified coverage divided by total valid coverage;
uncovered probes remain missing. Duplicate prepared probe IDs are rejected.
Sturgeon uses reference-CpG-filtered per-read extraction and bounded majority
voting in its native probe neighborhoods. `sturgeon_python` can explicitly select
the Python interpreter in the user-licensed Sturgeon environment; otherwise the
interpreter next to `sturgeon_executable` is used.

Valid unmethylated CpGs remain measured data. Zero covered CpGs or zero measured
classifier probes produce explicit no-call statuses. Old processing receipts and
changed prediction/probe files cannot satisfy the new resume checks. Native
class scores and measured-probe counts are retained at full precision under
`07_methylation/`; no target score is supplied to the classifier.

### Scripted per-sample methylation assignments

For scripted setup, supply `--classifier assigned --methylation-assignments assignments.tsv`
with `--analysis both` or `--analysis methylation`. Use tab-separated columns:

```text
sample	classifier
MARROW_CASE	marlin
CNS_CASE	sturgeon
OTHER_CASE	skip
```

Include exactly one row per selected sample, using the final sample names.
The usual POD5 or modified-base BAM option supplies the signal location.
Setup validates the table and stores a copy inside the project. With terminal
questions, choose `assigned` and answer once per sample instead of preparing a TSV.
