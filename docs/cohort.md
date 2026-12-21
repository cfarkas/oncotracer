# Nanopore cell types

<div class="ot-diagram ot-process" markdown="1">

**Native DNA**
![DNA from a mixture of cells passes through a nanopore](assets/cell-types/signal.svg)
5mC and 5hmC calls

**Cell fractions**
![The methylation pattern of each cell type contributes to the fitted mixture](assets/cell-types/fractions.svg)
Reference cell types

**Binding regions**
![Modification at a site and nearby DNA differs between observed and expected profiles](assets/cell-types/regions.svg)
Site minus flanks

**Group comparison**
![Illustrative residuals for two groups, A and B](assets/cell-types/groups.svg)
Measured minus expected

</div>

Use `oncotracer cohort` to estimate the fraction of DNA from each reference cell type in human blood, bone marrow or brain tissue. The program runs locally on a CPU. The standard browser workflow is unchanged.

In blood and marrow, the upper track shows what the reads measured at factor sites and in nearby DNA. The lower track shows what the estimated cell mixture predicts. Their site–flank differences can disagree. The **residual** is the difference left after subtracting the prediction. [Try a cell mixture](#measured-expected-and-residual).

[Start with POD5](#make-a-modified-bam) · [Check a BAM](#check-a-modified-bam) · [Make CpG counts](#make-cpg-counts) · [Run the analysis](#run-the-analysis)

## Install and cache the reference

On Linux with Python 3.10–3.13, install the optional dependencies in a virtual environment.

```bash
python3 -m venv cohort-env
source cohort-env/bin/activate
python -m pip install "oncotracer[cohort] @ https://github.com/cfarkas/oncotracer/releases/download/v8.0.0/oncotracer-8.0.0-py3-none-any.whl"
oncotracer cohort --fetch-only
```

The last command downloads and verifies the [131 MB reference](cohort_reference.md) once. You can run the analysis without downloading training datasets. The [Zenodo record](https://doi.org/10.5281/zenodo.25469261) includes the reference and its noncommercial research terms. To work offline, copy the file to the analysis machine and pass `--model /path/to/oncotracer-cohort-v1.npz`. The software checks its size and SHA-256 before loading it. For a shared machine, keep the output directory private.

## Supported files

**Use the modified BAM directly when available.** It works for blood, marrow and brain. Brain estimates require individual read identities. For blood and marrow you can also use a table of CpG counts. Choose one format and one calling method for each comparison.

### Make a modified BAM

Start with the raw Nanopore signal (POD5) for **one library**. If several samples shared a flow cell, separate the barcodes first. Plain FASTQ records lack the signal needed to recover methylation.

Install [Dorado](https://software-docs.nanoporetech.com/dorado/latest/basecaller/simplex/) and [SAMtools](https://www.htslib.org/doc/samtools-sort.html). Use the uncompressed human GRCh38 reference FASTA. In the following Bash example, replace `pod5/L01`, `GRCh38.fa` and the sample name `L01` with your paths and library code.

```bash
set -o pipefail
mkdir -p calls
dorado basecaller sup,5mCG_5hmCG pod5/L01 --recursive \
    --reference GRCh38.fa --modified-bases-threshold 0 \
    | samtools sort -@ 4 -o calls/L01.bam -
samtools index calls/L01.bam
```

Dorado [aligns the reads](https://software-docs.nanoporetech.com/dorado/latest/basecaller/alignment/) and records 5-methylcytosine (5mC) and 5-hydroxymethylcytosine (5hmC) probabilities at CpGs. The [zero reporting threshold](https://software-docs.nanoporetech.com/dorado/latest/basecaller/mods/) retains low modification probabilities so that unmodified bases can contribute to depth. OncoTracer filters the calls during analysis.

This example uses R10.4.1 E8.2 reads at 400 bases per second. Check that your [Dorado models](https://software-docs.nanoporetech.com/dorado/latest/models/list/) support both modifications. Record the Dorado version and exact models and keep them fixed across libraries. A GPU speeds up basecalling. Repeat the commands for each library using a new output name.

### Check a modified BAM

```bash
samtools quickcheck -v calls/L01.bam
samtools view -c -d MM calls/L01.bam
samtools view -c -d ML calls/L01.bam
```

The first command should finish silently. The next two count alignments with modification positions (`MM`) and probabilities (`ML`). Both counts should be positive. These counts alone do not establish usable coverage. OncoTracer checks for paired 5mC and 5hmC calls and filters on mapping and base quality. See `qc.tsv` after the run.

Keep base qualities and unique read names. Sort by genomic coordinate. The reader checks GRCh38 autosome lengths and accepts `1` or `chr1`. Put `calls/L01.bam` in the [sample table](#prepare-the-sample-table) to use it directly.

### Make CpG counts

For blood or marrow, activate the environment above and run the [v8 conversion script](assets/cell-types/cpg_counts.py) once per BAM. It processes reads locally and writes one row per covered autosomal CpG. The download contains code only.

```bash
curl -fsSL https://cfarkas.github.io/oncotracer/assets/cell-types/cpg_counts.py -o cpg_counts.py
echo '03f2f5d6b85835abeeb9f90c7d258a9e7431f93a7d8680a02307e8821e3b2576  cpg_counts.py' | sha256sum --check - &&
    python cpg_counts.py calls/L01.bam calls/L01.parquet
```

Use `calls/L01.parquet` in place of the BAM in the [sample table](#prepare-the-sample-table). You can preview the first five rows without loading the full file.

```bash
python - <<'PY'
import pyarrow.parquet as pq

table = pq.ParquetFile("calls/L01.parquet")
print(next(table.iter_batches(batch_size=5)).to_pandas().to_string(index=False))
PY
```

For existing `.parquet`, `.tsv` or `.tsv.gz` tables, use the following five integer columns. Include a header in text files.

| Column | Value |
| --- | --- |
| `chrom` | Autosome number, 1–22 |
| `start` | Zero-based coordinate of the forward C in GRCh38 |
| `depth` | Confident calls, including unmodified cytosines |
| `m` | 5mC calls |
| `h` | 5hmC calls |

Combine strands at the forward C. Sort by chromosome number and position, with one row per CpG and `m + h ≤ depth`. Missing CpGs are unmeasured. A regional average cannot recover individual sites.

The converter applies the [binding-region confidence rule](cohort_reference.md#calling-and-inference). A table shares one depth across both analyses. With a BAM, the cell model can also use the combined 5mC and 5hmC probability. Cell estimates can therefore differ slightly between formats.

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
| `factor_profiles.tsv` | Site and flank percentages, the difference measured in the reads, the difference predicted by the cell mixture and the [residual](#measured-expected-and-residual). |
| `factor_coverage.tsv` and `factor_tests.tsv` | Eligible factors, effect sizes in percentage points, label assignments, two-sided P and adjusted q. Positive effects indicate higher values in the first group. |
| `discovery_selection.tsv` and `cross_study_columns.tsv` | Selection statistics and the heatmap column order when using `--discovery`. |

PDF and PNG plots accompany the tables. Blood bars show the mean of the encoder and Bayesian estimates (EB50). Black dots show nonnegative least squares (NNLS). The Tian and Zhou brain panels report 90% read-bootstrap intervals and simulation errors. A dot in the atlas heatmap flags an interval wider than 30 percentage points or a 90th-percentile error above 20 points in mixtures containing that state.

The heatmaps show factors with q below 0.05 in either comparison. Violins show factors passing both. With `--discovery`, the named study determines which factors appear and which tests receive stars. Points from other cohorts are descriptive. Open symbols mark mixed or unknown material. The tables retain all eligible tests, including null results. The plots use one through four stars for q below 0.05, 0.01, 0.001 and 0.0001.

## Measured, expected and residual

Take one factor in one sample. Compare the percentage of modified CpGs in its binding regions with the percentage in nearby DNA (the flanks). Subtract the flank percentage each time. A difference between percentages is expressed in **percentage points (pp)**.

| Value in `factor_profiles.tsv` | How to read it |
| --- | --- |
| **Measured** (`observed`) | The reads give `site_observed` minus `flank_observed`. A negative value means less modification at the sites than in the flanks. |
| **Expected** (`expected`) | EB50 estimates the DNA share of each of 17 normal blood cell states. OncoTracer weights their reference patterns by those shares over the same covered regions. The prediction is `site_expected` minus `flank_expected`. |
| **Residual** (`residual`) | Measured minus expected. Zero means the mixture predicts the measured difference exactly. A negative residual puts the measurement below the prediction. A positive one puts it above. |

### Try a different cell mixture

In this example the reads stay fixed. Two reference cell types have 60% and 80% modification at the sites and both have 75% in the flanks. Move the slider to change how much DNA each contributes.

<div class="ot-mixture">
  <label for="ot-share">DNA from cell type A</label>
  <input id="ot-share" type="range" min="0" max="100" step="5" value="50" disabled>
  <div class="ot-mix-key"><span id="ot-state-a">A · 50%</span><span id="ot-state-b">B · 50%</span></div>
  <div class="ot-mix-bar" aria-hidden="true"><div></div></div>
  <div role="status" aria-live="polite" aria-atomic="true">
    <div><b>Measured in reads</b><span>65% − 75% = −10 pp</span></div>
    <div><b>Expected from the mixture</b><span id="ot-expected">70% − 75% = −5 pp</span></div>
    <div><b>Residual</b><span id="ot-residual">−10 − (−5) = −5 pp</span></div>
    <p id="ot-meaning">The measured difference is 5 points below the prediction.</p>
  </div>
</div>

At 75% type A the residual is zero. The sites still show 65% modification. The cell mixture now predicts the entire 10-point drop from flanks to sites.

### Read the plots

**Heatmaps** subtract the factor’s row mean before assigning colors. With `--discovery` the mean is calculated separately in each study. White means close to that mean. **Violin plots** use the original residuals. Their zero line means measured and expected agree.

**Group tests** compare the first group with the second, separately for the measured differences and the residuals. For example, a residual effect of −2 pp means the first group averaged 2 points lower after accounting for the estimated cell mixture. The expected value supplies the baseline for this calculation.

Each cell state contributes its estimated DNA share times its reference site–flank difference to the **expected** value. The residual belongs to the whole sample. A large contribution can reflect an abundant cell type, a strong reference pattern or both. These data alone cannot identify a cell of origin or a malignant clone.

## Limits of interpretation

A reference fraction describes the share of the fitted DNA mixture. Malignant cells can resemble several normal states. The residual can reflect differences in cell state, incomplete reference coverage or technical effects. Neither estimate establishes tumor purity, protein binding or transcriptional activity. Treat the results as research measurements. See [reference sources and statistical methods](cohort_reference.md).
