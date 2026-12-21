"""Frozen CPU inference for blood, marrow and central nervous system tissue."""

import numpy as np
from scipy.optimize import nnls
from scipy.special import betaln, expit, ndtr, softmax
from scipy.sparse import csr_matrix


def em_mixture(L, weight, iterations=3000, tolerance=1e-8):
    """Maximum-likelihood mixture proportions for per-read class likelihoods (SQUAREM-accelerated EM)."""
    K = L.shape[1]

    def step(a):
        denominator = L @ a
        g = a * ((weight / np.maximum(denominator, 1e-300)) @ L)
        return g / g.sum()

    def loglik(a):
        return float(weight @ np.log(np.maximum(L @ a, 1e-300)))

    a = np.full(K, 1.0 / K)
    current = loglik(a)
    for _ in range(iterations // 3):
        a1 = step(a)
        a2 = step(a1)
        r = a1 - a
        v = a2 - a1 - r
        norm_v = np.sqrt((v * v).sum())
        if norm_v < 1e-14:
            a = a2
            break
        alpha = -np.sqrt((r * r).sum()) / norm_v
        proposal = np.clip(a - 2 * alpha * r + alpha * alpha * v, 0, None)
        if proposal.sum() <= 0:
            proposal = a2
        proposal = step(proposal / proposal.sum())
        value = loglik(proposal)
        if not np.isfinite(value) or value < current - 1e-10:
            proposal, value = a2, loglik(a2)
        change = np.abs(proposal - a).max()
        a, current = proposal, value
        if change < tolerance:
            break
    return a, current


def simplex_qp(gram, target):
    """Minimize x'Gx/2 - b'x subject to x >= 0 and sum(x) = 1."""
    size = len(target)
    x = np.zeros(size)
    x[np.argmax(target - 0.5 * gram.diagonal())] = 1
    active = x > 0
    for _ in range(8 * size + 20):
        support = np.flatnonzero(active)
        anchor, free = support[-1], support[:-1]
        trial = np.zeros(size)
        if len(free):
            # On this face x[anchor] = 1 - sum(x[free]).
            cross = gram[free, anchor]
            hessian = (
                gram[np.ix_(free, free)] - cross[:, None] - cross[None, :] + gram[anchor, anchor]
            )
            rhs = target[free] - target[anchor] - cross + gram[anchor, anchor]
            trial[free] = np.linalg.solve(hessian, rhs)
        trial[anchor] = 1 - trial[free].sum()
        negative = active & (trial < -1e-11)
        if negative.any():
            step = np.min(x[negative] / (x[negative] - trial[negative]))
            x += step * (trial - x)
            active &= x > 1e-12
            x[~active] = 0
            continue
        x = np.maximum(trial, 0)
        gradient = gram @ x - target
        direction = np.where(active, np.inf, gradient - gradient[anchor])
        entering = np.argmin(direction)
        if direction[entering] >= -1e-10:
            return x / x.sum()
        active[entering] = True
    raise ArithmeticError("Simplex QP did not reach a feasible optimum")


def encoder(ref, sites, calls, modified):
    """Forward pass of the supervised encoder. The decoder was used during training."""

    def linear(x, name):
        return ref[name + ".weight"] @ x + ref[name + ".bias"]

    gate = np.clip(1.2 * expit(ref["gates.log_alpha"]) - 0.1, 0, 1)
    beta = modified / np.maximum(1, calls)
    coverage = np.log1p(np.minimum(50, sites)) / np.log(51.0)
    x = np.concatenate([(beta - 0.5) * gate, gate, coverage * gate]).reshape(3, -1)
    x[:, calls == 0] = 0
    out = linear(x.ravel().astype("f4"), "encoder.0")
    out = (out - out.mean()) / np.sqrt(out.var() + 1e-5)
    out = out * ref["encoder.1.weight"] + ref["encoder.1.bias"]
    for layer in ("encoder.4", "encoder.7"):
        out = linear(out * ndtr(out), layer)
    latent = out * ndtr(out)
    parent = softmax(linear(latent, "parent_head"))
    child = linear(latent, "child_head")
    membership = ref["child_parent"]
    result = np.zeros(len(child))
    for i, weight in enumerate(parent):
        mask = membership == i
        result[mask] = weight * softmax(child[mask])
    return result / result.sum()


def bayesian(atlas, sites, calls, modified):
    """Profile the beta-binomial over six within-molecule correlations."""
    ok = (sites > 0) & (calls > 0)
    n = calls[ok]
    copies = np.maximum(1, np.rint(n / sites[ok]))
    weights = np.minimum(copies, 3)
    m = (modified[ok] / copies)[:, None]
    other = ((n - modified[ok]) / copies)[:, None]
    background = np.log(0.02) + betaln(m + 1, other + 1)
    mu = np.clip(atlas[ok], 0.005, 0.995)
    best = -np.inf
    for rho in (0.02, 0.1, 0.25, 0.45, 0.65, 0.85):
        k = 1 / rho - 1
        a, b = mu * k, (1 - mu) * k
        loglik = np.logaddexp(np.log(0.98) + betaln(m + a, other + b) - betaln(a, b), background)
        peak = loglik.max(axis=1)
        alpha, ll = em_mixture(np.exp(loglik - peak[:, None]), weights)
        ll += weights @ peak
        if ll > best:
            best, fractions = ll, alpha
    return fractions


def blood(counts, ref):
    loc = np.searchsorted(ref["marker_key"], ref["blood_key"])
    sites, calls, modified = (counts[k][loc] for k in ("sites", "calls", "modified"))
    qc = dict(markers=int((sites > 0).sum()), sites=int(sites.sum()), calls=int(calls.sum()))
    if qc["markers"] < 50 or qc["sites"] < 100:
        return None, qc
    # Reduce very deep regions to the range used in the synthetic mixtures.
    copies = np.maximum(1, np.rint(calls / np.maximum(1, sites)))
    scale = np.minimum(1, 30 / copies)
    s = np.minimum(sites, 200)
    n = np.rint(calls * scale)
    m = np.rint(modified * scale)
    ed = encoder(ref, s, n, m)
    brm = bayesian(ref["bayes"], s, n, m)
    eb50 = (ed + brm) / 2
    # The comparator is the mean of three original fits on separate marker panels.
    comparison = []
    for i in range(3):
        ix = np.searchsorted(ref["marker_key"], ref[f"nn_key{i}"])
        a = ref[f"nn_ref{i}"]
        size = counts["sites"][ix]
        sel = (size > 0) & np.isfinite(a).all(axis=1)
        result = np.full(len(ed), np.nan)
        if sel.sum() >= 50 and size[sel].sum() >= 100:
            w = np.sqrt(np.minimum(size[sel], 20))
            x = (counts["beta_sum"][ix[sel]] / size[sel]).astype("f4")
            coeff = nnls(a[sel] * w[:, None], x * w, maxiter=10000)[0]
            if coeff.sum() > 0:
                result[:] = 0
                result[ref[f"nn_use{i}"]] = coeff / coeff.sum()
        comparison.append(result)
    return dict(fraction=eb50, encoder=ed, bayesian=brm, nnls=np.mean(comparison, axis=0)), qc


def brain(counts, ref, panel, order=0):
    n, m = counts[panel]
    observed = n > 0
    a = ref[panel + "_ref"][observed]
    reads = int(counts[panel + "_reads"])
    rank = np.linalg.matrix_rank(a[:, 1:] - a[:, :1]) if len(a) else 0
    qc = dict(markers=len(a), calls=int(n.sum()), reads=reads, rank=int(rank))
    if reads < 100 or len(a) < 50 or n.sum() < 200 or rank != a.shape[1] - 1:
        return None, qc
    w = np.minimum(n[observed], 20)
    gram = a.T @ (a * w[:, None]) / w.sum()
    target = a.T @ (w * m[observed] / n[observed]) / w.sum()
    pred = dict(fraction=simplex_qp(gram, target))
    pred.update(uncertainty(ref[panel + "_ref"], counts[panel + "_events"], n, reads, order))
    return pred, qc


def uncertainty(atlas, events, depth, reads, order):
    """Keep every call on one molecule together in resampling and simulation."""
    rid, site, value = events
    size, k = atlas.shape

    def transform(n):
        w = np.minimum(n, 20)
        good = w > 0
        a = atlas[good]
        if len(a) < k - 1 or np.linalg.matrix_rank(a[:, 1:] - a[:, :1]) < k - 1:
            return lambda m: np.full(k, np.nan)
        gram = a.T @ (a * w[good, None]) / w.sum()
        matrix = a.T * (w[good] / n[good]) / w.sum()
        return lambda m: simplex_qp(gram, matrix @ m[good])

    rng = np.random.default_rng([20261201, order])
    boot = []
    for _ in range(100):
        mult = rng.multinomial(reads, np.full(reads, 1 / reads))[rid]
        n = np.bincount(site, weights=mult, minlength=size)
        m = np.bincount(site, weights=mult * value, minlength=size)
        boot.append(transform(n)(m))
    valid = np.isfinite(boot).all(axis=1)
    bounds = np.full((2, k), np.nan)
    if valid.any():
        bounds = np.quantile(np.array(boot)[valid], [0.05, 0.95], axis=0)

    # Four pure and 24 mixed tests per state on this sample's coverage mask.
    rng = np.random.default_rng([480133, order])
    sets = [[j] for _ in range(4) for j in range(k)]
    for _ in range(24):
        sets.extend(np.array_split(rng.permutation(k), int(np.ceil(k / 4))))
    solve = transform(depth)
    errors = [[] for _ in range(k)]
    for chosen in sets:
        proportions = rng.dirichlet(np.ones(len(chosen)))
        count = 1 + rng.multinomial(reads - len(chosen), proportions)
        origins = rng.permutation(np.repeat(chosen, count))
        simulated = rng.random(len(site)) < atlas[site, origins[rid]]
        estimate = solve(np.bincount(site, weights=simulated, minlength=size))
        for j, truth in zip(chosen, count / reads):
            errors[j].append(abs(estimate[j] - truth))
    p90 = np.quantile(errors, 0.9, axis=1)
    return dict(
        lower90=bounds[0],
        upper90=bounds[1],
        bootstrap_valid=int(valid.sum()),
        positive_recovery_p90_error=p90,
        stable=(bounds[1] - bounds[0] <= 0.30) & (p90 <= 0.20),
    )


def design(ref):
    n = len(ref["factor"])
    indices = ref["tile_indices"]
    return csr_matrix(
        (np.ones(len(indices)), indices, ref["tile_indptr"]), shape=(2 * n, len(ref["tf_key"]))
    )


def contrasts(counts, ref, matrix, fraction):
    """Give each covered 1 kb bin one vote in the measured and predicted profiles."""
    n, m = counts["tf_n"], counts["tf_m"]
    keep = n > 0
    actual = m[keep] / n[keep]
    expected = ref["normal"][keep] @ fraction
    weights = matrix[:, keep]
    support = weights.getnnz(axis=1)
    obs, pred = (
        100
        * (weights @ np.column_stack([actual, expected]))
        / np.where(support > 0, support, np.nan)[:, None]
    ).T
    sites, flanks = np.split(support, 2)
    so, fo = np.split(obs, 2)
    se, fe = np.split(pred, 2)
    return dict(
        factor=ref["factor"],
        site_bins=sites,
        flank_bins=flanks,
        site_observed=so,
        flank_observed=fo,
        site_expected=se,
        flank_expected=fe,
        observed=so - fo,
        expected=se - fe,
        residual=(so - fo) - (se - fe),
    )
