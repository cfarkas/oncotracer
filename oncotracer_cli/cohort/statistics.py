"""Compare participant profiles within specimen and study strata."""

from itertools import combinations
from math import comb, prod

import numpy as np
import pandas as pd
from scipy.stats import false_discovery_control, ttest_ind


def permutation_test(labels, strata, y, draws=99999, seed=43451):
    """Two-sided test of the overlap-weighted difference.

    Residualizing the indicator within each stratum gives a fixed denominator.
    Enumerate exact tails by sorting one partial sum and looking up its two
    cutoffs for each sum on the other side. Use bounded randomization when
    the exact lookup arrays would be too large.
    """
    labels = np.asarray(labels, bool)
    y = np.asarray(y, dtype=float)
    if y.ndim != 2 or len(y) != len(labels) or not np.isfinite(y).all():
        raise ValueError("Invalid contrast matrix")
    if draws < 1 or seed < 0:
        raise ValueError("Use positive permutations and a nonnegative random seed")
    weights = labels.astype(float)
    parts = []
    for ids in strata:
        ids = np.asarray(ids)
        k = int(labels[ids].sum())
        weights[ids] -= k / len(ids)
        if not k or k == len(ids):
            continue
        b = y[ids] - y[ids].mean(axis=0)
        if 2 * k > len(ids):
            k, b = len(ids) - k, -b
        parts.append((comb(len(ids), k), k, b))
    if not parts:
        raise ValueError("No tissue within a study has both comparison groups")
    score = weights @ y
    effect = score / (weights @ weights)
    total = prod(p[0] for p in parts)
    parts.sort(key=lambda x: -x[0])
    largest = parts[0][0]
    # Bound the number of combinations and the size of index arrays.
    if (
        largest <= 300000
        and total // largest <= 300000
        and sum(n * k for n, k, _ in parts) <= 4000000
    ):
        blocks = []
        for n, k, b in parts:
            choices = np.fromiter(
                combinations(range(len(b)), k), dtype=np.dtype(("i4", (k,))), count=n
            )
            blocks.append((choices, b))
        p = np.ones(len(score))
        for j, limit in enumerate(np.abs(score) - 1e-9):
            if limit <= 0:
                continue
            terms = [b[:, j][idx].sum(axis=1) for idx, b in blocks]
            first = np.sort(terms[0])
            remaining = np.array([0.0])
            for term in terms[1:]:
                remaining = np.add.outer(remaining, term).ravel()
            hits = np.searchsorted(first, -limit - remaining, side="right")
            hits += len(first) - np.searchsorted(first, limit - remaining, side="left")
            p[j] = int(hits.sum()) / total
        return effect, p, "exact", total

    rng = np.random.default_rng(seed)
    hits = np.zeros(len(score), dtype=np.int64)
    chunk = max(1, min(512, 1000000 // len(labels)))
    for start in range(0, draws, chunk):
        n = min(chunk, draws - start)
        scores = np.zeros((n, len(score)))
        for _, k, b in parts:
            idx = np.argpartition(rng.random((n, len(b))), k - 1, axis=1)[:, :k]
            mask = np.zeros((n, len(b)))
            np.put_along_axis(mask, idx, 1, axis=1)
            scores += mask @ b
        hits += (np.abs(scores) >= np.abs(score) - 1e-9).sum(axis=0)
    return effect, (hits + 1) / (draws + 1), "monte_carlo", draws


def factor_tests(data, pair, draws, seed, pooled=False):
    """Use the same coverage family for every cohort, including controls at screening."""
    labels = list(pair)
    audit = data.groupby("factor")[["site_bins", "flank_bins"]].min()
    audit["eligible"] = audit.min(axis=1) >= 50
    keep = audit.index[audit.eligible]
    tests = []
    problems = []
    if not len(keep):
        return (
            pd.DataFrame(),
            audit,
            ["No factor passed the 50-bin rule in every assessable blood sample"],
        )
    values = data[data.factor.isin(keep)]
    meta = values.drop_duplicates("sample").set_index("sample")
    cases = meta[meta.group.isin(labels)].copy()
    cohorts = list(cases.groupby("study"))
    if pooled and len(cohorts) > 1:
        cohorts.append(("Pooled", cases))
    for name, group in cohorts:
        valid = group.groupby(["study", "tissue"]).group.transform("nunique") == 2
        group = group[valid & ~group.tissue.str.lower().isin(["mixed", "unknown", "unspecified"])]
        if not len(group):
            problems.append(f"{name} has no comparable specimen strata")
            continue
        y = np.hstack(
            [
                values.pivot(index="sample", columns="factor", values=k)
                .loc[group.index, keep]
                .to_numpy()
                for k in ("observed", "residual")
            ]
        )
        label = group.group.eq(labels[0]).to_numpy()
        strata = group.groupby(["study", "tissue"]).indices.values()
        est, p, method, n = permutation_test(label, strata, y, draws, seed)
        tests.append(
            pd.DataFrame(
                dict(
                    study=name,
                    first=labels[0],
                    second=labels[1],
                    n_first=label.sum(),
                    n_second=(~label).sum(),
                    test=method,
                    assignments=n,
                    contrast=np.repeat(["Observed", "Residual"], len(keep)),
                    factor=np.tile(keep, 2),
                    estimate=est,
                    p=p,
                    q=false_discovery_control(p),
                    family_size=len(p),
                )
            )
        )
    if not cohorts:
        problems.append("Neither comparison group is present in assessable blood samples")
    return (pd.concat(tests, ignore_index=True) if tests else pd.DataFrame()), audit, problems


def cell_tests(cells, pair):
    """Unpaired, equal-variance comparison of fractions. Tissue effects can confound it."""
    rows = []
    selected = cells[(cells.panel == "Blood17") & cells.group.isin(pair) & cells.fraction.notna()]
    for (study, cell), d in selected.groupby(["study", "cell_type"]):
        a, b = [d.loc[d.group == k, "fraction"].to_numpy() * 100 for k in pair]
        if min(len(a), len(b)) < 2:
            continue
        p = ttest_ind(a, b, equal_var=True).pvalue if np.ptp(a) or np.ptp(b) else np.nan
        rows.append(
            dict(
                study=study,
                cell_type=cell,
                first=pair[0],
                second=pair[1],
                n_first=len(a),
                n_second=len(b),
                estimate=a.mean() - b.mean(),
                p=p,
            )
        )
    df = pd.DataFrame(rows)
    if len(df):
        # Undefined tests still count towards the number of attempted comparisons.
        df["q"] = df.groupby("study").p.transform(lambda p: false_discovery_control(p.fillna(1)))
        df.loc[df.p.isna(), "q"] = np.nan
    return df
