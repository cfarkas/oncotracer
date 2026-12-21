# Nanopore cohort analysis

Use `oncotracer cohort` to estimate which reference cell populations contribute DNA to a sample. With two groups of blood or bone marrow samples, you can also compare methylation at transcription factor binding regions before and after accounting for cell composition. This command runs locally on a CPU. It reads existing modified-base calls. You can keep using the browser for the standard workflow.

## Install and cache the reference

On Linux with Python 3.10–3.13, install the optional dependencies in a virtual environment.

```bash
python3 -m venv cohort-env
source cohort-env/bin/activate
python -m pip install "oncotracer[cohort] @ https://github.com/cfarkas/oncotracer/releases/download/v8.0.0/oncotracer-8.0.0-py3-none-any.whl"
oncotracer cohort --fetch-only
```

The last command downloads the [reference archive](https://github.com/cfarkas/oncotracer/releases/tag/cohort-reference-v1) and prints the path to the verified [pretrained reference](cohort_reference.md) (131 MB). The first analysis also fetches it if needed. No training datasets or GPU are required. To work offline, copy the file to the analysis machine and pass `--model /path/to/oncotracer-cohort-v1.npz`. The software checks its size and SHA-256 before loading it. For a shared machine, keep the output directory private.

## Prepare the sample table

Save one row per library in a tab-separated file called `samples.tsv`. Use exactly these seven column names. Paths can be absolute or relative to this table. The example illustrates the format. Two participants per group are too few for reliable inference.

```text
sample	participant	study	group	tissue	domain	path
L01	P01	Local	ALL	BM	blood	calls/L01.bam
L02	P02	Local	ALL	BM	blood	calls/L02.bam
L03	P03	Local	AML	BM	blood	calls/L03.bam
L04	P04	Local	AML	BM	blood	calls/L04.bam
N01	P05	Local	Control	PB	blood	calls/N01.bam
N02	P06	Local	Control	PB	blood	calls/N02.bam
C01	P07	Local	Tumor	CNS	cns	calls/C01.bam
```

* Use unique `sample` codes. Use the same `participant` code for libraries from one person. For group tests choose one library per person in a study. For pooled tests use independent participant codes across studies.
* `study` identifies the source cohort. Reserve `Pooled` for combined results. `group` contains your comparison labels. Here ALL denotes acute lymphoblastic leukemia and AML acute myeloid leukemia.
* Use the same `tissue` code for comparable material, such as PB for peripheral blood or BM for bone marrow. Use `Mixed` or `Unknown` for ambiguous specimens. Only strata with both groups contribute to the factor test.
* Choose `blood` for blood or marrow and `cns` for central nervous system tissue. The command fits the corresponding reference. It does not classify the tumor.

### Supported files

**Modified BAM**. Use coordinate-sorted human GRCh38 alignments with base qualities, paired 5-methylcytosine (5mC) and 5-hydroxymethylcytosine (5hmC) probabilities in MM and ML tags, and a unique read name per molecule. The reader checks autosome lengths and accepts contigs named `1` or `chr1`. Use a consistent caller and model across samples. Plain FASTQ files cannot supply these measurements.

**CpG counts for blood**. Use `.parquet`, `.tsv` or `.tsv.gz`, with integer columns `chrom`, `start`, `depth`, `m` and `h`. For each strand-collapsed CpG, give the autosome number (1–22), the zero-based position of the forward C, confident depth and the separate counts of 5mC and 5hmC. Sort by numeric chromosome then position. Include each CpG once. Require `m + h ≤ depth`. Missing CpGs are unmeasured. A regional summary cannot recover these positions. Counts supply a shared denominator for both analyses, so keep different calling pipelines in separate study strata.

## Run the analysis

Check the table and paths before starting a large run.

```bash
oncotracer cohort --samples samples.tsv --dry-run
oncotracer cohort --samples samples.tsv --outdir results/cohort --jobs 2
```

Add comparisons to the same run. Unchanged inputs reuse cached counts. Choose the group names exactly as they appear in the table.

```bash
oncotracer cohort --samples samples.tsv --outdir results/cohort --jobs 2 \
    --cell-contrast ALL Control --contrast ALL AML
```

Each worker loads its own reference. Start with one or two workers. For a study and an independent discovery series, give each a different `study` value. To select factors in the public leukemia series and display them in your own samples, append `--discovery GSE280090` to the command above. Include the public count files as rows in your manifest. The model contains no evaluation samples. To fit an additional combined comparison within study and tissue strata, append `--pooled`. These two options can be used together.

## Read the results

Look in `results/cohort/results/`. A failed rerun leaves the previous results in place. A successful rerun moves them to `history/`. Use `run.json` to check settings, software versions, file checksums and reasons for skipped analyses.

| Files | Interpretation |
| --- | --- |
| `qc.tsv` | Read coverage and whether each reference panel could be fitted. Low coverage produces missing fractions. |
| `fractions.tsv` and `lineages.tsv` | The `fraction` column ranges from 0 to 1. Each reference panel sums to one per assessable library. Plot values are percentages. |
| `embedding.tsv` and `region_overlap.tsv` | A descriptive t-SNE map and shared-region distances. At least six mutually comparable libraries and 100 shared regions and variation in both profiles per pair are needed. |
| `cell_tests.tsv` | First group minus second in percentage points. The two-sided unpaired Student’s t-test compares participants, with raw P and adjusted q for the 17 blood states. Compare like specimens because this test does not adjust for material. |
| `factor_profiles.tsv` | Measured and expected methylation in binding regions and flanks. The residual is the observed site–flank difference minus the expected site–flank difference. |
| `factor_coverage.tsv` and `factor_tests.tsv` | Eligible factors, effect sizes in percentage points, label assignments, two-sided P and adjusted q. Positive effects indicate higher values in the first group. |
| `discovery_selection.tsv` and `cross_study_columns.tsv` | Selection statistics and the heatmap column order when using `--discovery`. |

PDF and PNG plots accompany the tables. Blood bars show the mean of the encoder and Bayesian estimates (EB50). Black dots show nonnegative least squares (NNLS). The Tian and Zhou brain panels report 90% read-bootstrap intervals and simulation errors. A dot in the atlas heatmap flags an interval wider than 30 percentage points or a 90th-percentile error above 20 points in mixtures containing that state.

The heatmaps show factors with q below 0.05 in either comparison. Violins show factors passing both. Heatmap values are centered by factor. With `--discovery`, centering is separate for each study and the selection and stars use the named study. Points from other cohorts are descriptive. Open symbols mark mixed or unknown material. The tables retain all eligible tests, including null results. The plots use one through four stars for q below 0.05, 0.01, 0.001 and 0.0001.

## Limits of interpretation

A reference fraction describes the share of the fitted DNA mixture. Malignant cells can resemble several normal states. The residual can reflect differences in cell state, incomplete reference coverage or technical effects. Neither estimate establishes tumor purity, protein binding or transcriptional activity. Treat the results as research measurements. See [reference sources and statistical methods](cohort_reference.md).
