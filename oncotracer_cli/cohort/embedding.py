"""Map shared methylation without treating lack of coverage as zero."""

from itertools import combinations
import numpy as np
import pandas as pd


def joint(meta, matrix):
    from sklearn.manifold import TSNE
    from threadpoolctl import threadpool_limits

    n = len(meta)
    distance = np.zeros((n, n))
    rows = []
    for i, j in combinations(range(n), 2):
        both = np.isfinite(matrix[i]) & np.isfinite(matrix[j])
        count = int(both.sum())
        d = np.nan
        if count >= 100:
            a, b = matrix[i, both], matrix[j, both]
            if np.ptp(a) and np.ptp(b):
                d = np.sqrt(max(0, 2 * (1 - np.corrcoef(a, b)[0, 1])))
        distance[i, j] = distance[j, i] = d
        rows.append(
            dict(
                first=meta["sample"].iat[i],
                second=meta["sample"].iat[j],
                shared_regions=count,
                correlation_distance=d,
            )
        )
    coverage = np.isfinite(matrix).sum(axis=1)
    ids = list(range(n))
    # Resolve missing pairs by dropping the least connected sample. Use
    # observed region count to break ties, without consulting diagnosis.
    while len(ids) > 1:
        missing = np.isnan(distance[np.ix_(ids, ids)]).sum(axis=0)
        if not missing.max():
            break
        drop = max(range(len(ids)), key=lambda i: (missing[i], -coverage[ids[i]]))
        ids.pop(drop)
    out = meta.assign(observed_regions=coverage, included=meta.index.isin(ids), x=np.nan, y=np.nan)
    if len(ids) < 6:
        return pd.DataFrame(), pd.DataFrame(rows)
    with threadpool_limits(limits=1):
        pos = TSNE(
            n_components=2,
            perplexity=5,
            metric="precomputed",
            init="random",
            random_state=20261117,
            learning_rate="auto",
            max_iter=2000,
            method="exact",
        ).fit_transform(distance[np.ix_(ids, ids)])
    out.loc[ids, ["x", "y"]] = pos.astype("f8")
    return out, pd.DataFrame(rows)
