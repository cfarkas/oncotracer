# Run your first sample

This guide starts with sequencing files on your computer and ends with a results dashboard. To practice with public reads, use the [Illumina and Nanopore tutorial](quick_start.md).

## What you provide, and what OncoTracer prepares

| Bring to setup | What to enter or select |
| --- | --- |
| Completed sequencing files | For paired-end Illumina, select both FASTQ files (R1 and R2). For Nanopore, select the library folder with the passed reads in `fastq_pass/`. [File layouts](inputs.md) |
| Sample records | Enter one ID per sample. Use your records to assign **Cancer** or **Normal** and select **Fresh** or **FFPE** (formalin-fixed, paraffin-embedded). For methylation, also provide the specimen tissue. |
| A project folder | Choose a folder outside your input directories. OncoTracer writes its settings in `config/` and its reports in `results/`. |

OncoTracer checks the files, prepares the reference genome and suggests a memory and processor budget. You can reuse an existing [reference index](reference_indexes.md).

## 1. Open setup

After [installation](installation.md), run:

```bash
oncotracer --interactive --backend docker
```

Keep the terminal open. Open the full address printed there, including the part after `#`. If you work on a remote server, use the [SSH instructions](headless.md#remote-browser-through-ssh).

## 2. Check the analysis tools

If setup reports a missing image, review the proposed download and click **Install and verify**. Wait for verification to finish. The first installation can take time to download the programs and references.

## 3. Select the samples

Choose **Illumina** or **Oxford Nanopore** and select the preservation method. Browse to the reads and check the sample list. Pair the correct R1 and R2 files. For Nanopore, keep each person's library or barcode separate. Assign each sample its role and select the project folder.

## 4. Choose analyses and methylation inputs

Choose **Copy-number analysis (CNA)** to find DNA gains and losses. Enable small-variant calling if you also want single-base changes and short insertions or deletions. For Nanopore methylation, choose **CNA and methylation** or **Methylation classification**.

| Nanopore input available | Select in setup |
| --- | --- |
| Reads and matching raw signal in POD5 files | **Rockfish**. Its managed profile requires R10.4.1 E8.2, 400 bases/s, 5 kHz signal. Check the sequencing record. |
| Reads and matching BAM files containing modified-base calls (`MM` and `ML` tags) | **Modkit** to reuse those calls. |
| Only FASTQ files or ordinary alignments | **Skip methylation** for that sample. It can still contribute to copy-number or variant analysis. |

Assign blood and bone marrow samples to **MARLIN** for leukemia research. Assign central nervous system samples to **Sturgeon** for brain tumor research. Use **Skip methylation** for other tissues or unknown specimen types. Both classifier groups can run in one project. Classifier outputs are research predictions.

![Sample assignment controls for MARLIN, Sturgeon and Skip methylation](assets/tutorial/methylation-6.3-assignments.png)

Review the license before using Sturgeon or FFPErase. For other chemistries, file formats or optional tools, see [Nanopore methylation](configuration/methylation.md) and [small variants](variants.md).

## 5. Start the analysis

Review the processor and memory budget. Click **Save configuration and check**. Confirm the sample names, enabled analyses and project folder. Resolve any errors shown, then click **Run analysis**. The browser displays progress for each sample.

## 6. Open or resume your results

Click **Open results**, or open `results/index.html` in the project folder. Check which samples completed each requested analysis before interpreting the tables or plots. The saved settings are in `config/run.yml`. [Read the results](outputs.md)

To resume, choose **Continue an existing analysis** and select the same project. OncoTracer checks completed outputs and runs the remaining steps. [Stop or resume a run](running.md#resume-behavior)
