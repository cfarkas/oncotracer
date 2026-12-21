# Nanopore cell types reference

<div class="ot-diagram" markdown="1">

**Blood and marrow**
![Distinct reference profiles contribute to the estimated mixture](assets/cell-types/fractions.svg)
17 cell states

**Brain tissue**
![A neuron and a branching glial cell illustrate two brain cell classes](assets/cell-types/brain.svg)
Tian (7) and Zhou (38)

**Site profiles**
![CpGs in the binding region and the two flanks](assets/cell-types/regions.svg)
Blood and marrow

**Measured − expected**
![Schematic residuals for participants in two groups](assets/cell-types/groups.svg)
Within specimen type

</div>

[Run Nanopore cell types](cohort.md) · [Reference version 1 on Zenodo](https://doi.org/10.5281/zenodo.25469261)

**File** `oncotracer-cohort-v1.npz`, 131,448,481 bytes.

**SHA-256** `f2ccbbc8eaf0a71cd0ab17bc7ab996a2e89772ecb86db7530bf715016dbc6478`

**Format** `oncotracer.cohort.v1`. Compressed numeric and fixed-length string arrays for CPU inference with OncoTracer 8.0.0. The reader disables Python object deserialization.

## Intended use

Estimate DNA fractions in native human nanopore libraries from blood, bone marrow or central nervous system tissue. Compare CpG modification at reference transcription factor binding regions in blood or marrow. The bundle holds fitted parameters, cell-type averages and genomic indices. It excludes patient identifiers, reads, clinical data, individual measurements, training examples, coverage masks and study predictions. Coverage patterns from study libraries informed training simulations and marker selection. Keep input files, caches and output tables private.

## Reference panels

* **Blood and marrow.** The 247 reference profiles represent 76 source groups across nine public studies. Profiles from a shared source can have different cell labels. The training panel contains basophils, eosinophils, erythroid progenitors, hematopoietic stem and multipotent progenitors, lymphoid progenitors, megakaryocytes, memory B cells, memory CD4 T cells, memory CD8 T cells, monocytes, myeloid progenitors, natural killer cells, naive B cells, naive CD4 T cells, naive CD8 T cells, neutrophils and regulatory T cells. The panel has no malignant class.
* **Cell fractions.** The supervised encoder uses 9,496 regions with their modification fraction, availability and coverage. Learned gates feed layers of 512, 256 and 64 units and separate lineage and cell-state heads. The decoder contributed to training. A beta-binomial mixture estimates fractions using the same region panel and six candidate dispersion levels. EB50 averages the two normalized vectors with equal weights. The NNLS comparator averages three separate reference fits. Blood estimation requires 50 covered marker regions and 100 covered sites.
* **Brain.** Tian provides seven cell types at 32,790 CpGs. Zhou provides 38 states at 6,000 CpGs. Each atlas uses a separate depth-weighted least-squares fit with nonnegative fractions constrained to sum to one. Weights are capped at depth 20. The fit requires 100 informative reads, 50 covered markers, 200 confident calls and full rank of the cell-state contrasts. Intervals use 100 whole-read bootstrap draws. Each state is present in four pure and 24 mixed tests under the library’s coverage pattern. These tests measure recovery within the reference. They cannot validate clinical identity.
* **Sample map.** The index contains 70,339 autosomal methylation regions. Distances use the square root of twice one minus the Pearson correlation of region means at shared loci. The software removes poorly connected libraries before t-SNE. Adding libraries can change map coordinates.
* **Factor profiles.** We retained 389,109 eligible 1 kb regions with complete normal-state profiles after excluding segmental duplications and windows within 5 kb of the cell markers. For 157 factors the bundle stores a sparse, derived site and flank membership matrix. Site bins have support from at least two reference tracks. Flanks are offset by 5 kb. Duplicate bins and same-factor site overlaps are excluded from the flanks. Different factors can share bins.

## Calling and inference

Mapped primary alignments must have mapping quality and base quality of at least 20. We exclude secondary, supplementary, duplicate and quality-failed reads. For the cell panels, combined 5mC and 5hmC probability bytes totaling at least 204 count as modified. Totals of at most 49 count as canonical. For blood cell markers the whole CpG dyad must lie in the bin. For the factor analysis either modification byte must reach 205 or their sum must be at most 50 for a canonical call. Both marks contribute to the modified fraction. Ambiguous calls are omitted. The readout cannot attribute a change to one chemical mark.

For each factor, take the mean percentage of modified CpGs across covered binding bins and subtract the mean across covered flanks. Each bin counts once. The reads give the **measured** difference.

For the **expected** difference, calculate the same quantity for each normal reference state on the same bins. Multiply each difference by that state’s estimated DNA fraction and add the 17 contributions. This is equivalent to mixing the references in each bin first.

The **residual** is measured minus expected, in percentage points. For example, a measured drop of 10 points and an expected drop of 5 points leave a residual of −5 points. [Change the cell mixture and see how this calculation works](cohort.md#measured-expected-and-residual).

A factor needs at least 50 covered site bins and 50 flank bins in **every assessable blood library** in the manifest, including controls. This common coverage filter precedes group comparisons. Label permutations preserve the number in each group within each study and specimen type. For a stratum with group sizes `a` and `b`, the mean difference receives weight `a × b / (a + b)`. Only strata containing both groups enter the test.

For tractable designs the command counts exact two-sided tails by combining partial sums. For larger designs it samples 99,999 assignments by default and adds one to both the exceedance count and the denominator. Use `--seed` and `--permutations` to control the sampled test. Benjamini–Hochberg adjustment covers measured and residual tests together for all eligible factors, separately per study and for the optional pooled analysis. A significant residual does not establish which cell type produced it.

## Sources and attribution

* Public blood reference series from NCBI Gene Expression Omnibus — [GSE167998](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE167998), [GSE186458](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE186458), [GSE104405](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE104405), [GSE63409](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE63409), [GSE87196](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE87196), [GSE311289](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE311289), [GSE184269](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE184269), [GSE206842](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE206842) and [GSE49667](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE49667). The fitted panel uses designated reference profiles from each series.
* Yoshiaki Yasumizu and contributors, [MEnet](https://github.com/yyoshiaki/MEnet/tree/7303e9ac316719da2a34dcde19fcb76c05320df2). We converted selected region coordinates to window indices. The source uses [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/).
* Manqi Cai and Jiebiao Wang, [scMD](https://github.com/randel/scMD/tree/9b4f52f4bc22ab1e39266f61a80233597e6b52c1). We selected and converted sites from the Tian seven-cell reference. Zhou and colleagues, [Human Cell Epigenome Atlas](https://huggingface.co/datasets/zhoujt1994/HumanCellEpigenomeAtlas_subtype_bw) and [GSE326618](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE326618). We derived a 38-state central nervous system panel. The source packages identify the MIT license.
* [SCRIPro](https://doi.org/10.1093/bioinformatics/btae466) provided the human binding tracks used to calculate consensus regions. No original tracks or SCRIPro software are included.
* [GRCh38](https://www.ncbi.nlm.nih.gov/datasets/genome/GCF_000001405.40/) supplies the autosomal CpG coordinate system. Segmental duplication filters use the [UCSC hg38 annotations](https://genome.ucsc.edu/cgi-bin/hgTables?db=hg38). The archive contains coordinate deltas and no reference sequence.

## Terms

OncoTracer cohort reference v1, Carlos Farkas, 2026. The compiled reference is for noncommercial research under [Creative Commons Attribution–NonCommercial 4.0 International](https://creativecommons.org/licenses/by-nc/4.0/). Credit the source studies and this version, indicate changes and retain the applicable notices. Original sources retain their own terms. OncoTracer software has a separate MIT license.

The following MIT notice applies to the relevant portions of the scMD and Human Cell Epigenome Atlas sources, with attribution to the authors above.

> Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the “Software”), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions.
>
> The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED “AS IS”, WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
