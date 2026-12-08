# Cite OncoTracer

## Cite the exact version you used

Record the software version and source commit with your results:

```bash
oncotracer --version
oncotracer provenance --json
```

For an analysis run with the release documented here, cite Carlos Farkas, *OncoTracer*, version 6.3.1 (2026), and link to the [software release](https://github.com/cfarkas/oncotracer/releases/tag/v6.3.1). For a different version, cite the release or commit that produced your results.

Report the sequencing platform, specimen preservation, reference genome, caller, copy-number bin size and any optional analyses. For variants, state whether you used a matched normal. For methylation, identify the modified-base caller and classifier. Use the recorded tool versions and [run summary](outputs.md).

## Cite the methods you rely on

A reproducible report should also cite the relevant upstream methods/software, not only OncoTracer:

- [SAMURAI](https://github.com/dincalcilab/samurai) for the upstream LP-WGS workflow;
- [QDNAseq](https://bioconductor.org/packages/QDNAseq/) for the standard Illumina route;
- [ichorCNA](https://github.com/broadinstitute/ichorCNA) for the standard ONT/liquid-biopsy route;
- aligner and other native dependencies recorded by the [selected backend and optional environments](containers.md).

For small-variant analysis, cite only the components actually used:

- [GATK Mutect2](https://gatk.broadinstitute.org/hc/en-us/articles/360035531132--How-to-Call-somatic-mutations-using-GATK4-Mutect2), [FreeBayes](https://github.com/freebayes/freebayes), [bcftools](https://samtools.github.io/bcftools/), or [Strelka2](https://github.com/Illumina/strelka) for Illumina;
- [Clair3](https://github.com/HKU-BAL/Clair3) or [ClairS-TO](https://github.com/HKU-BAL/ClairS-TO) for ONT;
- [FFPERASE](https://github.com/papaemmelab/nf-ffperase), [Varlociraptor](https://varlociraptor.github.io/) and [ANNOVAR](https://annovar.openbioinformatics.org/) when their assessment/annotation stages ran.

Follow each project's citation instructions and record the actual version/model
revision. For optional methylation, also cite the basecaller, modification tools
and classifier used; see [methylation configuration](configuration/methylation.md).
For Sturgeon, acknowledge the [UMC Utrecht team](https://github.com/UMCUGenetics/sturgeon)
and cite [Vermeulen, Pagès-Gallego, Kester et al., Nature (2023)](https://doi.org/10.1038/s41586-023-06615-2).

Cite Nextflow if you ran a workflow that used it. The run manifest and stage logs identify the programs used.

## Cite public example data separately

Software citation does not replace dataset attribution. For the HCC1143 six-FASTQ example, cite:

- public archive project [PRJNA454331](https://www.ebi.ac.uk/ena/browser/view/PRJNA454331);
- the exact run accessions in `examples/hcc1143_lpwgs/manifest.tsv`;
- [Ben-David et al., Nature Communications (2018)](https://doi.org/10.1038/s41467-018-05729-w).

For any other public data, record archive, project, sample/run accessions, retrieval date, checksums, and the associated study.

## Minimum reproducibility record

Archive with the result:

```bash
oncotracer --version
oncotracer provenance --json
oncotracer doctor --backend conda
```

For Conda, preserve explicit package specifications for all five core prefixes
and every selected optional environment, including separately installed ONT tools.
For containers, preserve the immutable image digest and provenance emitted from
inside that exact image, in addition to the host launcher's provenance.

Keep the release's `release-provenance.json` alongside the saved configuration.

Also preserve:

- unedited run YAML and samplesheet/ONT mapping table;
- input file checksums and source accessions;
- reference assembly and identity/checksum (normally hg38; matching hg19 is supported for standalone BAM variants);
- caller, analysis type, bin size, and refinement parameters;
- workflow summary, native run manifest and `.oncotracer-native/trace.tsv`;
- hardware/executor/runtime information;
- any manual exclusions or reruns;
- primary stage-02/03 tables and QC reports;
- if variants ran, `08_variants/variant_status.json`, `variant_provenance.json`,
  original/final caller VCFs, assessment tables and annotation database identities;
- explicit matched-normal sample mapping for Strelka2 somatic, and reasons for
  skipped or unevaluated assessments.

## Research-use scope

OncoTracer is a research workflow for CNA analysis with optional small-variant and methylation branches. It is not a standalone diagnostic system or a medical device. Evaluate research findings against pathology and independently validated clinical tests.

Low-pass read-depth CNA analysis can support broad/focal gain and loss detection
and CNA-burden/aneuploidy research. CNA output alone does not establish SNVs,
indels, balanced rearrangements, most fusions, methylation class, expression/protein
state, copy-neutral LOH, clonality, or biallelic status. Separate optional variant
or methylation modules analyze their own evidence; their successful execution is
not a sensitivity benchmark or clinical validation. Sensitivity depends on coverage, bin size, tumor fraction, ploidy, normal contamination, library quality, reference/mappability, and caller assumptions.

Optional classifier, literature, model, and pathology-concordance outputs are hypotheses or compatibility summaries. They do not validate pathology and must be reviewed against primary CNA tables, morphology, IHC, cytogenetics, clinical-grade sequencing, and other appropriate assays.

## Data governance and privacy

- Use de-identified research identifiers in samplesheets and pathology tables.
- Include only pathology columns needed for the planned analysis.
- Do not send identifiable clinical text to network services or public issue trackers.
- Confirm institutional approval, consent/data-use conditions, and computing policy before analysis.
- Treat public cell-line/tutorial results as software demonstrations, not clinical validation.

## Licensing and reuse

The repository currently does not include a standalone `LICENSE` file. Do not assume that public visibility grants unrestricted redistribution or commercial reuse. Contact the repository owner for licensing clarification, and follow the licenses/citation requirements of every bundled or downloaded dependency and dataset.

FFPERASE has additional conditions: its
[pinned license](https://github.com/papaemmelab/nf-ffperase/blob/b0dd56cbd0a939896a966b9ce30c4d719b158170/LICENSE)
requires MSK's express written permission to publish research results. OncoTracer's
download acknowledgment does not grant that permission. ANNOVAR software/databases
remain separately obtained under their own terms.

## GPU caller acknowledgements

GPU inference uses the pretrained models and implementations from [Clair3](https://github.com/HKU-BAL/Clair3) and [ClairS-TO](https://github.com/HKU-BAL/ClairS-TO). Please cite their papers and follow their licenses. OncoTracer applies documented device-placement, float32-precision and memory-budget repairs to the pinned caller versions; it does not train replacement models or change their thresholds. [GPU validation and limits](gpu.md) describe the tested scope.
