# Model benchmarks

How accurately can DNA methylation reveal the cell types in a mixed sample? These tests start with known amounts of DNA from different cell types and compare each estimate with the amount used to make the mixture.

For blood, **EB50** averages two estimates, one from a supervised encoder–decoder and one from a Bayesian read mixture. If they estimate 10% and 30% B-cell DNA, EB50 reports 20%. For brain, **QP** (quadratic programming) fits the reference cell types to the methylation measurements. It gives more weight to sites with more reads and constrains the fractions to total 100%. Figure 4 uses these two methods.

## Selected methods

<!-- BEGIN overview -->

| Evaluation set | Figure 4 method | Mixtures | Types present / tested | Macro F1 | Mean error (pp) |
| --- | --- | --- | --- | --- | --- |
| Held-out blood donors | EB50 | 576 | 5 / 17 | 89.9% | 18.02 |
| Tian brain atlas | QP | 760 | 7 / 7 | 96.8% | 3.33 |
| Zhou brain atlas | QP | 3,528 | 38 / 38 | 71.7% | 18.79 |

<!-- END overview -->

The presence threshold is **5%** for both the known mixture and the model prediction. In the blood test, five of the 17 candidate types reached that threshold in at least one mixture.

**Precision** asks what fraction of positive calls were correct. **Recall** asks what fraction of known positives the model found. **F1** combines precision and recall. **Macro F1** gives equal weight to each type with a known positive. **Mean error** measures the percentage of DNA assigned to the wrong cell types, averaged over mixtures (pp = percentage points). It is half the sum of the absolute differences between estimated and known percentages.

## Confusion matrices

Read across a row. In the blood EB50 matrix, 1,228 of the 1,412 known type–mixture positives were called present (87.0%). The other 184 were missed. The bottom row shows what happened when the cell type was absent. Select another method under the same dataset to compare its calls.

<!-- BEGIN matrices -->

<div class="bm-grid">
<section class="bm-panel" aria-label="Held-out blood donors">
<h3>Held-out blood donors</h3>
<p class="bm-meta">576 mixtures · 17 types</p>
<div class="bm-options" data-benchmark="Held-out blood donors">
<details open>
<summary>EB50 · 50:50 consensus</summary>
<table class="bm-matrix"><caption class="bm-sr">Held-out blood donors, EB50 · 50:50 consensus. Counts and percentages within the known class.</caption><thead><tr><th scope="col">Known / called</th><th scope="col">Present</th><th scope="col">Absent</th></tr></thead><tbody><tr><th scope="row">Present</th><td class="bm-tone-4"><strong>1,228</strong><small>87.0%</small></td><td class="bm-tone-1"><strong>184</strong><small>13.0%</small></td></tr><tr><th scope="row">Absent</th><td class="bm-tone-0"><strong>326</strong><small>3.9%</small></td><td class="bm-tone-5"><strong>8,054</strong><small>96.1%</small></td></tr></tbody></table>
<p class="bm-stats">Precision <b>79.0%</b><br>Type-balanced recall <b>86.9%</b></p>
</details>
<details>
<summary>ED · Supervised encoder–decoder</summary>
<table class="bm-matrix"><caption class="bm-sr">Held-out blood donors, ED · Supervised encoder–decoder. Counts and percentages within the known class.</caption><thead><tr><th scope="col">Known / called</th><th scope="col">Present</th><th scope="col">Absent</th></tr></thead><tbody><tr><th scope="row">Present</th><td class="bm-tone-3"><strong>1,009</strong><small>71.5%</small></td><td class="bm-tone-2"><strong>403</strong><small>28.5%</small></td></tr><tr><th scope="row">Absent</th><td class="bm-tone-0"><strong>390</strong><small>4.7%</small></td><td class="bm-tone-5"><strong>7,990</strong><small>95.3%</small></td></tr></tbody></table>
<p class="bm-stats">Precision <b>72.1%</b><br>Type-balanced recall <b>71.4%</b></p>
</details>
<details>
<summary>BRM · Bayesian read mixture</summary>
<table class="bm-matrix"><caption class="bm-sr">Held-out blood donors, BRM · Bayesian read mixture. Counts and percentages within the known class.</caption><thead><tr><th scope="col">Known / called</th><th scope="col">Present</th><th scope="col">Absent</th></tr></thead><tbody><tr><th scope="row">Present</th><td class="bm-tone-4"><strong>1,274</strong><small>90.2%</small></td><td class="bm-tone-1"><strong>138</strong><small>9.8%</small></td></tr><tr><th scope="row">Absent</th><td class="bm-tone-1"><strong>521</strong><small>6.2%</small></td><td class="bm-tone-4"><strong>7,859</strong><small>93.8%</small></td></tr></tbody></table>
<p class="bm-stats">Precision <b>71.0%</b><br>Type-balanced recall <b>90.2%</b></p>
</details>
<details>
<summary>bVAE · Bulk variational autoencoder</summary>
<table class="bm-matrix"><caption class="bm-sr">Held-out blood donors, bVAE · Bulk variational autoencoder. Counts and percentages within the known class.</caption><thead><tr><th scope="col">Known / called</th><th scope="col">Present</th><th scope="col">Absent</th></tr></thead><tbody><tr><th scope="row">Present</th><td class="bm-tone-4"><strong>1,166</strong><small>82.6%</small></td><td class="bm-tone-1"><strong>246</strong><small>17.4%</small></td></tr><tr><th scope="row">Absent</th><td class="bm-tone-0"><strong>182</strong><small>2.2%</small></td><td class="bm-tone-5"><strong>8,198</strong><small>97.8%</small></td></tr></tbody></table>
<p class="bm-stats">Precision <b>86.5%</b><br>Type-balanced recall <b>82.5%</b></p>
</details>
<details>
<summary>aVAE · Adult-reference bulk VAE</summary>
<table class="bm-matrix"><caption class="bm-sr">Held-out blood donors, aVAE · Adult-reference bulk VAE. Counts and percentages within the known class.</caption><thead><tr><th scope="col">Known / called</th><th scope="col">Present</th><th scope="col">Absent</th></tr></thead><tbody><tr><th scope="row">Present</th><td class="bm-tone-4"><strong>1,167</strong><small>82.6%</small></td><td class="bm-tone-1"><strong>245</strong><small>17.4%</small></td></tr><tr><th scope="row">Absent</th><td class="bm-tone-0"><strong>184</strong><small>2.2%</small></td><td class="bm-tone-5"><strong>8,196</strong><small>97.8%</small></td></tr></tbody></table>
<p class="bm-stats">Precision <b>86.4%</b><br>Type-balanced recall <b>82.6%</b></p>
</details>
<details>
<summary>SM-NNLS · Reproducible-marker NNLS</summary>
<table class="bm-matrix"><caption class="bm-sr">Held-out blood donors, SM-NNLS · Reproducible-marker NNLS. Counts and percentages within the known class.</caption><thead><tr><th scope="col">Known / called</th><th scope="col">Present</th><th scope="col">Absent</th></tr></thead><tbody><tr><th scope="row">Present</th><td class="bm-tone-4"><strong>1,249</strong><small>88.5%</small></td><td class="bm-tone-1"><strong>163</strong><small>11.5%</small></td></tr><tr><th scope="row">Absent</th><td class="bm-tone-0"><strong>382</strong><small>4.6%</small></td><td class="bm-tone-5"><strong>7,998</strong><small>95.4%</small></td></tr></tbody></table>
<p class="bm-stats">Precision <b>76.6%</b><br>Type-balanced recall <b>88.4%</b></p>
</details>
<details>
<summary>4-EQ · Four-way equal</summary>
<table class="bm-matrix"><caption class="bm-sr">Held-out blood donors, 4-EQ · Four-way equal. Counts and percentages within the known class.</caption><thead><tr><th scope="col">Known / called</th><th scope="col">Present</th><th scope="col">Absent</th></tr></thead><tbody><tr><th scope="row">Present</th><td class="bm-tone-4"><strong>1,238</strong><small>87.7%</small></td><td class="bm-tone-1"><strong>174</strong><small>12.3%</small></td></tr><tr><th scope="row">Absent</th><td class="bm-tone-0"><strong>224</strong><small>2.7%</small></td><td class="bm-tone-5"><strong>8,156</strong><small>97.3%</small></td></tr></tbody></table>
<p class="bm-stats">Precision <b>84.7%</b><br>Type-balanced recall <b>87.7%</b></p>
</details>
<details>
<summary>4-FIT · Four-way fitted</summary>
<table class="bm-matrix"><caption class="bm-sr">Held-out blood donors, 4-FIT · Four-way fitted. Counts and percentages within the known class.</caption><thead><tr><th scope="col">Known / called</th><th scope="col">Present</th><th scope="col">Absent</th></tr></thead><tbody><tr><th scope="row">Present</th><td class="bm-tone-4"><strong>1,238</strong><small>87.7%</small></td><td class="bm-tone-1"><strong>174</strong><small>12.3%</small></td></tr><tr><th scope="row">Absent</th><td class="bm-tone-0"><strong>284</strong><small>3.4%</small></td><td class="bm-tone-5"><strong>8,096</strong><small>96.6%</small></td></tr></tbody></table>
<p class="bm-stats">Precision <b>81.3%</b><br>Type-balanced recall <b>87.6%</b></p>
</details>
<details>
<summary>4-MID · Four-way midpoint</summary>
<table class="bm-matrix"><caption class="bm-sr">Held-out blood donors, 4-MID · Four-way midpoint. Counts and percentages within the known class.</caption><thead><tr><th scope="col">Known / called</th><th scope="col">Present</th><th scope="col">Absent</th></tr></thead><tbody><tr><th scope="row">Present</th><td class="bm-tone-4"><strong>1,238</strong><small>87.7%</small></td><td class="bm-tone-1"><strong>174</strong><small>12.3%</small></td></tr><tr><th scope="row">Absent</th><td class="bm-tone-0"><strong>250</strong><small>3.0%</small></td><td class="bm-tone-5"><strong>8,130</strong><small>97.0%</small></td></tr></tbody></table>
<p class="bm-stats">Precision <b>83.2%</b><br>Type-balanced recall <b>87.6%</b></p>
</details>
<details>
<summary>BN-fit · Bayesian + NNLS</summary>
<table class="bm-matrix"><caption class="bm-sr">Held-out blood donors, BN-fit · Bayesian + NNLS. Counts and percentages within the known class.</caption><thead><tr><th scope="col">Known / called</th><th scope="col">Present</th><th scope="col">Absent</th></tr></thead><tbody><tr><th scope="row">Present</th><td class="bm-tone-4"><strong>1,272</strong><small>90.1%</small></td><td class="bm-tone-1"><strong>140</strong><small>9.9%</small></td></tr><tr><th scope="row">Absent</th><td class="bm-tone-0"><strong>410</strong><small>4.9%</small></td><td class="bm-tone-5"><strong>7,970</strong><small>95.1%</small></td></tr></tbody></table>
<p class="bm-stats">Precision <b>75.6%</b><br>Type-balanced recall <b>90.1%</b></p>
</details>
<details>
<summary>BNV-fit · Bayesian + NNLS + VAE</summary>
<table class="bm-matrix"><caption class="bm-sr">Held-out blood donors, BNV-fit · Bayesian + NNLS + VAE. Counts and percentages within the known class.</caption><thead><tr><th scope="col">Known / called</th><th scope="col">Present</th><th scope="col">Absent</th></tr></thead><tbody><tr><th scope="row">Present</th><td class="bm-tone-4"><strong>1,248</strong><small>88.4%</small></td><td class="bm-tone-1"><strong>164</strong><small>11.6%</small></td></tr><tr><th scope="row">Absent</th><td class="bm-tone-0"><strong>282</strong><small>3.4%</small></td><td class="bm-tone-5"><strong>8,098</strong><small>96.6%</small></td></tr></tbody></table>
<p class="bm-stats">Precision <b>81.6%</b><br>Type-balanced recall <b>88.3%</b></p>
</details>
<details>
<summary>BRM-NN · Bayesian + neural correction</summary>
<table class="bm-matrix"><caption class="bm-sr">Held-out blood donors, BRM-NN · Bayesian + neural correction. Counts and percentages within the known class.</caption><thead><tr><th scope="col">Known / called</th><th scope="col">Present</th><th scope="col">Absent</th></tr></thead><tbody><tr><th scope="row">Present</th><td class="bm-tone-4"><strong>1,244</strong><small>88.1%</small></td><td class="bm-tone-1"><strong>168</strong><small>11.9%</small></td></tr><tr><th scope="row">Absent</th><td class="bm-tone-0"><strong>230</strong><small>2.7%</small></td><td class="bm-tone-5"><strong>8,150</strong><small>97.3%</small></td></tr></tbody></table>
<p class="bm-stats">Precision <b>84.4%</b><br>Type-balanced recall <b>88.0%</b></p>
</details>
<details>
<summary>BV-fit · Bayesian + VAE</summary>
<table class="bm-matrix"><caption class="bm-sr">Held-out blood donors, BV-fit · Bayesian + VAE. Counts and percentages within the known class.</caption><thead><tr><th scope="col">Known / called</th><th scope="col">Present</th><th scope="col">Absent</th></tr></thead><tbody><tr><th scope="row">Present</th><td class="bm-tone-4"><strong>1,247</strong><small>88.3%</small></td><td class="bm-tone-1"><strong>165</strong><small>11.7%</small></td></tr><tr><th scope="row">Absent</th><td class="bm-tone-0"><strong>290</strong><small>3.5%</small></td><td class="bm-tone-5"><strong>8,090</strong><small>96.5%</small></td></tr></tbody></table>
<p class="bm-stats">Precision <b>81.1%</b><br>Type-balanced recall <b>88.3%</b></p>
</details>
<details>
<summary>EB-fit · Encoder + Bayesian</summary>
<table class="bm-matrix"><caption class="bm-sr">Held-out blood donors, EB-fit · Encoder + Bayesian. Counts and percentages within the known class.</caption><thead><tr><th scope="col">Known / called</th><th scope="col">Present</th><th scope="col">Absent</th></tr></thead><tbody><tr><th scope="row">Present</th><td class="bm-tone-4"><strong>1,229</strong><small>87.0%</small></td><td class="bm-tone-1"><strong>183</strong><small>13.0%</small></td></tr><tr><th scope="row">Absent</th><td class="bm-tone-0"><strong>338</strong><small>4.0%</small></td><td class="bm-tone-5"><strong>8,042</strong><small>96.0%</small></td></tr></tbody></table>
<p class="bm-stats">Precision <b>78.4%</b><br>Type-balanced recall <b>87.0%</b></p>
</details>
<details>
<summary>EBN-fit · Encoder + Bayesian + NNLS</summary>
<table class="bm-matrix"><caption class="bm-sr">Held-out blood donors, EBN-fit · Encoder + Bayesian + NNLS. Counts and percentages within the known class.</caption><thead><tr><th scope="col">Known / called</th><th scope="col">Present</th><th scope="col">Absent</th></tr></thead><tbody><tr><th scope="row">Present</th><td class="bm-tone-4"><strong>1,237</strong><small>87.6%</small></td><td class="bm-tone-1"><strong>175</strong><small>12.4%</small></td></tr><tr><th scope="row">Absent</th><td class="bm-tone-0"><strong>307</strong><small>3.7%</small></td><td class="bm-tone-5"><strong>8,073</strong><small>96.3%</small></td></tr></tbody></table>
<p class="bm-stats">Precision <b>80.1%</b><br>Type-balanced recall <b>87.6%</b></p>
</details>
<details>
<summary>EBV-fit · Encoder + Bayesian + VAE</summary>
<table class="bm-matrix"><caption class="bm-sr">Held-out blood donors, EBV-fit · Encoder + Bayesian + VAE. Counts and percentages within the known class.</caption><thead><tr><th scope="col">Known / called</th><th scope="col">Present</th><th scope="col">Absent</th></tr></thead><tbody><tr><th scope="row">Present</th><td class="bm-tone-4"><strong>1,235</strong><small>87.5%</small></td><td class="bm-tone-1"><strong>177</strong><small>12.5%</small></td></tr><tr><th scope="row">Absent</th><td class="bm-tone-0"><strong>288</strong><small>3.4%</small></td><td class="bm-tone-5"><strong>8,092</strong><small>96.6%</small></td></tr></tbody></table>
<p class="bm-stats">Precision <b>81.1%</b><br>Type-balanced recall <b>87.4%</b></p>
</details>
<details>
<summary>EG-NNLS · Encoder-gated NNLS</summary>
<table class="bm-matrix"><caption class="bm-sr">Held-out blood donors, EG-NNLS · Encoder-gated NNLS. Counts and percentages within the known class.</caption><thead><tr><th scope="col">Known / called</th><th scope="col">Present</th><th scope="col">Absent</th></tr></thead><tbody><tr><th scope="row">Present</th><td class="bm-tone-4"><strong>1,249</strong><small>88.5%</small></td><td class="bm-tone-1"><strong>163</strong><small>11.5%</small></td></tr><tr><th scope="row">Absent</th><td class="bm-tone-0"><strong>382</strong><small>4.6%</small></td><td class="bm-tone-5"><strong>7,998</strong><small>95.4%</small></td></tr></tbody></table>
<p class="bm-stats">Precision <b>76.6%</b><br>Type-balanced recall <b>88.4%</b></p>
</details>
<details>
<summary>MR-NNLS · Matched-reference NNLS</summary>
<table class="bm-matrix"><caption class="bm-sr">Held-out blood donors, MR-NNLS · Matched-reference NNLS. Counts and percentages within the known class.</caption><thead><tr><th scope="col">Known / called</th><th scope="col">Present</th><th scope="col">Absent</th></tr></thead><tbody><tr><th scope="row">Present</th><td class="bm-tone-4"><strong>1,123</strong><small>79.5%</small></td><td class="bm-tone-1"><strong>289</strong><small>20.5%</small></td></tr><tr><th scope="row">Absent</th><td class="bm-tone-1"><strong>879</strong><small>10.5%</small></td><td class="bm-tone-4"><strong>7,501</strong><small>89.5%</small></td></tr></tbody></table>
<p class="bm-stats">Precision <b>56.1%</b><br>Type-balanced recall <b>79.5%</b></p>
</details>
<details>
<summary>MethylVI · MethylVI + fraction readout</summary>
<table class="bm-matrix"><caption class="bm-sr">Held-out blood donors, MethylVI · MethylVI + fraction readout. Counts and percentages within the known class.</caption><thead><tr><th scope="col">Known / called</th><th scope="col">Present</th><th scope="col">Absent</th></tr></thead><tbody><tr><th scope="row">Present</th><td class="bm-tone-4"><strong>1,080</strong><small>76.5%</small></td><td class="bm-tone-1"><strong>332</strong><small>23.5%</small></td></tr><tr><th scope="row">Absent</th><td class="bm-tone-2"><strong>3,456</strong><small>41.2%</small></td><td class="bm-tone-3"><strong>4,924</strong><small>58.8%</small></td></tr></tbody></table>
<p class="bm-stats">Precision <b>23.8%</b><br>Type-balanced recall <b>76.4%</b></p>
</details>
<details>
<summary>O-NNLS · Original NNLS</summary>
<table class="bm-matrix"><caption class="bm-sr">Held-out blood donors, O-NNLS · Original NNLS. Counts and percentages within the known class.</caption><thead><tr><th scope="col">Known / called</th><th scope="col">Present</th><th scope="col">Absent</th></tr></thead><tbody><tr><th scope="row">Present</th><td class="bm-tone-3"><strong>1,054</strong><small>74.6%</small></td><td class="bm-tone-2"><strong>358</strong><small>25.4%</small></td></tr><tr><th scope="row">Absent</th><td class="bm-tone-1"><strong>1,189</strong><small>14.2%</small></td><td class="bm-tone-4"><strong>7,191</strong><small>85.8%</small></td></tr></tbody></table>
<p class="bm-stats">Precision <b>47.0%</b><br>Type-balanced recall <b>74.7%</b></p>
</details>
<details>
<summary>PA-NNLS · Platform-adjusted NNLS</summary>
<table class="bm-matrix"><caption class="bm-sr">Held-out blood donors, PA-NNLS · Platform-adjusted NNLS. Counts and percentages within the known class.</caption><thead><tr><th scope="col">Known / called</th><th scope="col">Present</th><th scope="col">Absent</th></tr></thead><tbody><tr><th scope="row">Present</th><td class="bm-tone-4"><strong>1,256</strong><small>89.0%</small></td><td class="bm-tone-1"><strong>156</strong><small>11.0%</small></td></tr><tr><th scope="row">Absent</th><td class="bm-tone-0"><strong>410</strong><small>4.9%</small></td><td class="bm-tone-5"><strong>7,970</strong><small>95.1%</small></td></tr></tbody></table>
<p class="bm-stats">Precision <b>75.4%</b><br>Type-balanced recall <b>88.9%</b></p>
</details>
<details>
<summary>T-ED · Targeted encoder–decoder</summary>
<table class="bm-matrix"><caption class="bm-sr">Held-out blood donors, T-ED · Targeted encoder–decoder. Counts and percentages within the known class.</caption><thead><tr><th scope="col">Known / called</th><th scope="col">Present</th><th scope="col">Absent</th></tr></thead><tbody><tr><th scope="row">Present</th><td class="bm-tone-3"><strong>991</strong><small>70.2%</small></td><td class="bm-tone-2"><strong>421</strong><small>29.8%</small></td></tr><tr><th scope="row">Absent</th><td class="bm-tone-1"><strong>475</strong><small>5.7%</small></td><td class="bm-tone-4"><strong>7,905</strong><small>94.3%</small></td></tr></tbody></table>
<p class="bm-stats">Precision <b>67.6%</b><br>Type-balanced recall <b>70.2%</b></p>
</details>
</div>
</section>
<section class="bm-panel" aria-label="Tian brain atlas">
<h3>Tian brain atlas</h3>
<p class="bm-meta">760 mixtures · 7 types</p>
<div class="bm-options" data-benchmark="Tian brain atlas">
<details open>
<summary>QP · Sum-to-one quadratic fit</summary>
<table class="bm-matrix"><caption class="bm-sr">Tian brain atlas, QP · Sum-to-one quadratic fit. Counts and percentages within the known class.</caption><thead><tr><th scope="col">Known / called</th><th scope="col">Present</th><th scope="col">Absent</th></tr></thead><tbody><tr><th scope="row">Present</th><td class="bm-tone-5"><strong>1,698</strong><small>96.8%</small></td><td class="bm-tone-0"><strong>56</strong><small>3.2%</small></td></tr><tr><th scope="row">Absent</th><td class="bm-tone-0"><strong>56</strong><small>1.6%</small></td><td class="bm-tone-5"><strong>3,510</strong><small>98.4%</small></td></tr></tbody></table>
<p class="bm-stats">Precision <b>96.8%</b><br>Type-balanced recall <b>96.8%</b></p>
</details>
<details>
<summary>DW-NNLS · Depth-weighted NNLS</summary>
<table class="bm-matrix"><caption class="bm-sr">Tian brain atlas, DW-NNLS · Depth-weighted NNLS. Counts and percentages within the known class.</caption><thead><tr><th scope="col">Known / called</th><th scope="col">Present</th><th scope="col">Absent</th></tr></thead><tbody><tr><th scope="row">Present</th><td class="bm-tone-5"><strong>1,696</strong><small>96.7%</small></td><td class="bm-tone-0"><strong>58</strong><small>3.3%</small></td></tr><tr><th scope="row">Absent</th><td class="bm-tone-0"><strong>62</strong><small>1.7%</small></td><td class="bm-tone-5"><strong>3,504</strong><small>98.3%</small></td></tr></tbody></table>
<p class="bm-stats">Precision <b>96.5%</b><br>Type-balanced recall <b>96.7%</b></p>
</details>
<details>
<summary>UW-NNLS · Uniform-weight NNLS</summary>
<table class="bm-matrix"><caption class="bm-sr">Tian brain atlas, UW-NNLS · Uniform-weight NNLS. Counts and percentages within the known class.</caption><thead><tr><th scope="col">Known / called</th><th scope="col">Present</th><th scope="col">Absent</th></tr></thead><tbody><tr><th scope="row">Present</th><td class="bm-tone-5"><strong>1,697</strong><small>96.8%</small></td><td class="bm-tone-0"><strong>57</strong><small>3.2%</small></td></tr><tr><th scope="row">Absent</th><td class="bm-tone-0"><strong>62</strong><small>1.7%</small></td><td class="bm-tone-5"><strong>3,504</strong><small>98.3%</small></td></tr></tbody></table>
<p class="bm-stats">Precision <b>96.5%</b><br>Type-balanced recall <b>96.7%</b></p>
</details>
</div>
</section>
<section class="bm-panel" aria-label="Zhou brain atlas">
<h3>Zhou brain atlas</h3>
<p class="bm-meta">3,528 mixtures · 38 types</p>
<div class="bm-options" data-benchmark="Zhou brain atlas">
<details open>
<summary>QP · Sum-to-one quadratic fit</summary>
<table class="bm-matrix"><caption class="bm-sr">Zhou brain atlas, QP · Sum-to-one quadratic fit. Counts and percentages within the known class.</caption><thead><tr><th scope="col">Known / called</th><th scope="col">Present</th><th scope="col">Absent</th></tr></thead><tbody><tr><th scope="row">Present</th><td class="bm-tone-4"><strong>6,944</strong><small>81.8%</small></td><td class="bm-tone-1"><strong>1,545</strong><small>18.2%</small></td></tr><tr><th scope="row">Absent</th><td class="bm-tone-0"><strong>3,959</strong><small>3.2%</small></td><td class="bm-tone-5"><strong>121,616</strong><small>96.8%</small></td></tr></tbody></table>
<p class="bm-stats">Precision <b>63.7%</b><br>Type-balanced recall <b>81.8%</b></p>
</details>
<details>
<summary>DW-NNLS · Depth-weighted NNLS</summary>
<table class="bm-matrix"><caption class="bm-sr">Zhou brain atlas, DW-NNLS · Depth-weighted NNLS. Counts and percentages within the known class.</caption><thead><tr><th scope="col">Known / called</th><th scope="col">Present</th><th scope="col">Absent</th></tr></thead><tbody><tr><th scope="row">Present</th><td class="bm-tone-4"><strong>6,925</strong><small>81.6%</small></td><td class="bm-tone-1"><strong>1,564</strong><small>18.4%</small></td></tr><tr><th scope="row">Absent</th><td class="bm-tone-0"><strong>4,130</strong><small>3.3%</small></td><td class="bm-tone-5"><strong>121,445</strong><small>96.7%</small></td></tr></tbody></table>
<p class="bm-stats">Precision <b>62.6%</b><br>Type-balanced recall <b>81.6%</b></p>
</details>
<details>
<summary>UW-NNLS · Uniform-weight NNLS</summary>
<table class="bm-matrix"><caption class="bm-sr">Zhou brain atlas, UW-NNLS · Uniform-weight NNLS. Counts and percentages within the known class.</caption><thead><tr><th scope="col">Known / called</th><th scope="col">Present</th><th scope="col">Absent</th></tr></thead><tbody><tr><th scope="row">Present</th><td class="bm-tone-4"><strong>6,896</strong><small>81.2%</small></td><td class="bm-tone-1"><strong>1,593</strong><small>18.8%</small></td></tr><tr><th scope="row">Absent</th><td class="bm-tone-0"><strong>4,274</strong><small>3.4%</small></td><td class="bm-tone-5"><strong>121,301</strong><small>96.6%</small></td></tr></tbody></table>
<p class="bm-stats">Precision <b>61.7%</b><br>Type-balanced recall <b>81.2%</b></p>
</details>
</div>
</section>
</div>

<!-- END matrices -->

<script defer src="matrix-picker.js"></script>

## Blood model comparison

The blood panel used **247 profiles from nine studies** covering 17 types. Profiles were grouped before marker selection and simulation. The three held-out development folds contained 1,728 mixtures in total. GSE35069 informed method selection. The 576 reporting mixtures used 30 profiles from six additional donors in GSE184269. Other donors from that study contributed to the reference panel. The 12 historical coverage patterns determined which sites could be observed. [GSE35069](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE35069) · [GSE184269](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE184269)

The five types with known positives in the reporting set were monocytes, natural killer cells, naïve B cells, naïve CD4 T cells and naïve CD8 T cells. The other twelve types can still generate false positives. This is why pooled precision and macro F1 answer different questions here.

<!-- BEGIN blood -->

| Method | Precision | Recall | Specificity | Type-balanced recall | Pooled F1 | Macro F1 | Mean error (pp) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| EB50 | 79.0% | 87.0% | 96.1% | 86.9% | 82.8% | 89.9% | 18.02 |
| ED | 72.1% | 71.5% | 95.3% | 71.4% | 71.8% | 79.7% | 23.47 |
| BRM | 71.0% | 90.2% | 93.8% | 90.2% | 79.5% | 90.8% | 15.30 |
| bVAE | 86.5% | 82.6% | 97.8% | 82.5% | 84.5% | 88.6% | 15.33 |
| aVAE | 86.4% | 82.6% | 97.8% | 82.6% | 84.5% | 88.6% | 15.30 |
| SM-NNLS | 76.6% | 88.5% | 95.4% | 88.4% | 82.1% | 90.7% | 12.85 |

<!-- END blood -->

**ED** is the supervised encoder–decoder and **BRM** is the Bayesian read mixture. **bVAE** is the variational autoencoder for bulk mixtures. **aVAE** uses the same architecture with additional adult reference profiles. **SM-NNLS** fits stable markers by nonnegative least squares. Pooled precision is the proportion of positive calls that were correct. Recall and specificity measure the proportions of known positives and negatives correctly called. Type-balanced recall gives equal weight to each type with positives.

EB50 remained the blood method under the study’s selection rule. Replacement required lower mean fraction error on both the pooled development folds and GSE35069, with at most a 0.01 loss of macro F1 on either set and additional coverage and comparator checks. On the reporting donors, SM-NNLS and bVAE both had lower fraction error than EB50. The full scores include the development folds, transfer study, reporting donors and separate read-level pilot panels.

### Recovering every cell type in a mixture

A method receives one correct result if all 17 presence or absence calls match the known composition. Each mixture contributes once to this paired EB50–bVAE comparison.

<!-- BEGIN paired -->

| Result | bVAE correct | bVAE incorrect |
| --- | --- | --- |
| EB50 correct | 214 | 51 |
| EB50 incorrect | 81 | 230 |

EB50 recovered the exact set in **265/576** mixtures and bVAE in **295/576**. The two-sided exact McNemar test on the 132 discordant pairs gives nominal *p* = 0.0113. The simulations reuse six donors and twelve coverage patterns. This comparison describes the benchmark.

<!-- END paired -->

## Brain reference panels

The Tian atlas defines seven broad brain types and the Zhou atlas defines 38 finer cell states. Each evaluation used fresh simulated mixtures from its own atlas, with observed nanopore coverage. Development mixtures informed the choice of QP across both atlases. The evaluation tests recovery within each reference atlas. Generalization to new brain donors or independent atlases remains unmeasured here. DW-NNLS and UW-NNLS denote depth-weighted and uniform-weight nonnegative least squares. [Tian et al.](https://doi.org/10.1126/science.adf5357) · [Zhou et al.](https://doi.org/10.1126/science.adx0673)

## Download the benchmark data

- The 7 December 2026 export of Supplementary Table 13 contains 192 model and evaluation-set records. Detection scores use a 0–1 scale and fraction errors use percentage points. [All model scores (CSV)](data/model-scores.csv)
- The 28 reporting-set matrices include 22 blood methods and three methods for each brain atlas. The underlying 509 cell-type rows reproduce the pooled and type-balanced scores. [Matrix totals and metrics (CSV)](data/detection-summary.csv) · [Counts by cell type (CSV)](data/cell-type-counts.csv)
- The four paired counts reproduce the exact-set comparison across the 576 simulated blood mixtures. [Paired EB50 and bVAE outcomes (CSV)](data/blood-paired-sets.csv)

From the repository root, run `python3 scripts/build_model_benchmarks.py --check` to verify the tables and matrices from the public aggregate data. The donor-level disease-group analysis has its own endpoint and reference labels. [Clinical-group benchmark](clinical.md)
