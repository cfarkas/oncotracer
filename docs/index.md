# OncoTracer user guide

OncoTracer uses low-pass whole-genome sequencing to find stretches of DNA that have gained or lost copies. It accepts Illumina or Oxford Nanopore reads. You can also call small variants and, with suitable Nanopore data, classify samples by DNA methylation. The software is for research use.

**Study results** · [Model benchmarks and confusion matrices](benchmarks/models/index.md) · [Leukemia and control predictions](benchmarks/models/clinical.md)

[Analyze a nanopore cohort](cohort.md) if you already have modified-base calls and want to estimate cell fractions or compare methylation at transcription factor binding regions.

## Run your first sample

[Install OncoTracer](installation.md), then start the setup in a terminal:

```bash
oncotracer --interactive --backend docker
```

Open the address printed in the terminal. Choose your sequencing platform, select the files and assign a sample name. Choose a project folder, click **Save configuration and check**, then **Run analysis**. When the run finishes, open `results/index.html` in that folder. [Step-by-step instructions](first_run.md)

## Choose your input

| What you have | What you can do |
| --- | --- |
| Illumina FASTQ files containing sequencing reads | Measure copy number and call small variants. For paired-end reads, provide both files for each sample. [Illumina inputs](inputs.md#illumina-input) |
| Oxford Nanopore FASTQ files | Measure copy number and call small variants. Keep reads from each sample together. [Nanopore inputs](configuration/ont.md) |
| Nanopore reads with matching raw signal (POD5) or an alignment file (BAM) containing modified-base calls | Classify blood or bone marrow samples with MARLIN, or central nervous system samples with Sturgeon. [Methylation analysis](configuration/methylation.md) |

To try the program before using your samples, follow the [public read tutorial](quick_start.md). To run a cohort from the command line, [prepare a sample table](launch.md).

## Read the results

- [Output files](outputs.md) explains the sample status, copy-number plots and result tables.
- [How OncoTracer works](native_architecture.md) describes the analysis steps. [Cite OncoTracer](citation_research_use.md) lists what to report with a study.
