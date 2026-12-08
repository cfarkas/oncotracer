# Clinical-group predictions

Can a single type of DNA measurement distinguish acute lymphoblastic leukemia (ALL), acute myeloid leukemia (AML) and controls? Supplementary Figure 5 compares copy number, genetic variants and methylation in 15 donors. Six had ALL, two had AML and seven were controls. Each provided blood or bone marrow for Nanopore sequencing.

## Leave-one-donor-out results

The test set aside one donor, used the other 14 to scale the measurements and calculate an average profile for each group, then assigned the donor to the closest profile. Each donor was tested once for each measurement type that yielded data. The chromosome model used 22 relative copy-number measurements. The variant model used six genome-wide substitution proportions. The methylation model used 17 EB50 cell fractions.

<!-- BEGIN clinical -->

| Molecular layer | Classified | Correct | Balanced recall | Macro F1 |
| --- | --- | --- | --- | --- |
| Chromosome copy number | 15 / 15 | 7 / 15 | 45.2% | 33.1% |
| Substitution profile | 15 / 15 | 8 / 15 | 40.5% | 43.2% |
| Methylation (EB50 fractions) | 15 / 15 | 10 / 15 | 50.8% | 48.9% |
| Targeted coding variants | 0 / 15 | — | — | — |

<!-- END clinical -->

The targeted 29-gene panel yielded no eligible alternate alleles under the coding-screen criteria. Its classification metrics are unavailable. The genome-wide substitution model used directly observed variants and can include inherited variants.

## Confusion matrices by donor

Rows give the recorded clinical group and columns the predicted group. Each cell shows the number of donors and its percentage of the recorded group. Balanced recall and macro F1 average the three clinical groups equally.

<!-- BEGIN matrices -->

<div class="bm-grid bm-clinical">
<section class="bm-panel" aria-label="Chromosome copy number"><h3>Chromosome copy number</h3><table class="bm-matrix"><caption class="bm-sr">Chromosome copy number. Recorded versus predicted group for 15 donors.</caption><thead><tr><th scope="col">Known / called</th><th scope="col">ALL</th><th scope="col">AML</th><th scope="col">Control</th></tr></thead><tbody><tr><th scope="row">ALL</th><td class="bm-tone-0"><strong>0</strong><small>0.0%</small></td><td class="bm-tone-3"><strong>3</strong><small>50.0%</small></td><td class="bm-tone-3"><strong>3</strong><small>50.0%</small></td></tr><tr><th scope="row">AML</th><td class="bm-tone-0"><strong>0</strong><small>0.0%</small></td><td class="bm-tone-3"><strong>1</strong><small>50.0%</small></td><td class="bm-tone-3"><strong>1</strong><small>50.0%</small></td></tr><tr><th scope="row">Control</th><td class="bm-tone-0"><strong>0</strong><small>0.0%</small></td><td class="bm-tone-1"><strong>1</strong><small>14.3%</small></td><td class="bm-tone-4"><strong>6</strong><small>85.7%</small></td></tr></tbody></table></section>
<section class="bm-panel" aria-label="Substitution profile"><h3>Substitution profile</h3><table class="bm-matrix"><caption class="bm-sr">Substitution profile. Recorded versus predicted group for 15 donors.</caption><thead><tr><th scope="col">Known / called</th><th scope="col">ALL</th><th scope="col">AML</th><th scope="col">Control</th></tr></thead><tbody><tr><th scope="row">ALL</th><td class="bm-tone-3"><strong>3</strong><small>50.0%</small></td><td class="bm-tone-3"><strong>3</strong><small>50.0%</small></td><td class="bm-tone-0"><strong>0</strong><small>0.0%</small></td></tr><tr><th scope="row">AML</th><td class="bm-tone-5"><strong>2</strong><small>100.0%</small></td><td class="bm-tone-0"><strong>0</strong><small>0.0%</small></td><td class="bm-tone-0"><strong>0</strong><small>0.0%</small></td></tr><tr><th scope="row">Control</th><td class="bm-tone-2"><strong>2</strong><small>28.6%</small></td><td class="bm-tone-0"><strong>0</strong><small>0.0%</small></td><td class="bm-tone-3"><strong>5</strong><small>71.4%</small></td></tr></tbody></table></section>
<section class="bm-panel" aria-label="Methylation (EB50 fractions)"><h3>Methylation (EB50 fractions)</h3><table class="bm-matrix"><caption class="bm-sr">Methylation (EB50 fractions). Recorded versus predicted group for 15 donors.</caption><thead><tr><th scope="col">Known / called</th><th scope="col">ALL</th><th scope="col">AML</th><th scope="col">Control</th></tr></thead><tbody><tr><th scope="row">ALL</th><td class="bm-tone-3"><strong>4</strong><small>66.7%</small></td><td class="bm-tone-1"><strong>1</strong><small>16.7%</small></td><td class="bm-tone-1"><strong>1</strong><small>16.7%</small></td></tr><tr><th scope="row">AML</th><td class="bm-tone-3"><strong>1</strong><small>50.0%</small></td><td class="bm-tone-0"><strong>0</strong><small>0.0%</small></td><td class="bm-tone-3"><strong>1</strong><small>50.0%</small></td></tr><tr><th scope="row">Control</th><td class="bm-tone-1"><strong>1</strong><small>14.3%</small></td><td class="bm-tone-0"><strong>0</strong><small>0.0%</small></td><td class="bm-tone-4"><strong>6</strong><small>85.7%</small></td></tr></tbody></table></section>
</div>

<!-- END matrices -->

The methylation-based model correctly assigned four of six ALL donors and six of seven controls. It missed both AML donors. All controls supplied peripheral blood, so specimen compartment can contribute to group differences. These figures describe an internal evaluation of 15 donors.

## Native methylation classifiers

OncoTracer also runs MARLIN on blood and Sturgeon on central nervous system samples. In the study, MARLIN produced an output for 16 of 16 assigned libraries and Sturgeon for 11 of 11. These are completion counts. Figure 1 reports their top classes and scores. Subtype-level accuracy for these two classifiers requires an independent comparison with matched pathology labels. [Native ONT methylation workflow](../../configuration/methylation.md)

The per-layer matrices are aggregated from the held-out predictions in Supplementary Table 15. The underlying count table includes the no-call column for each layer. [Clinical matrix counts (CSV)](data/clinical-group-counts.csv) · [Cell-fraction benchmarks](index.md)
