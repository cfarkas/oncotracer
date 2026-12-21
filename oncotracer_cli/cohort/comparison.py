"""Show the same factors in every study without selecting on validation outcomes."""

import numpy as np
import pandas as pd
from matplotlib import pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from .plots import save, stars, DIVERGE, PALETTE

UNSPECIFIED = ("mixed", "unknown", "unspecified")


def transfer(profiles, tests, study, dest):
    """Select on one study only. Other columns and points are descriptive."""
    chosen = tests[tests.study == study]
    if not len(chosen):
        return f"{study} has no valid within-specimen contrast"
    first, second = chosen.iloc[0][["first", "second"]]
    result = chosen.pivot(index="factor", columns="contrast", values="q")
    result = result.join(chosen[chosen.contrast == "Observed"].set_index("factor").estimate)
    result = result.sort_values("estimate")
    q = result[["Observed", "Residual"]]
    union = q[q.min(axis=1) < 0.05]
    common = q[q.max(axis=1) < 0.05].sort_values("Residual")
    if not len(union):
        return f"No factor passes the adjusted threshold in {study}"
    cohorts = [study] + sorted(set(profiles.study) - {study})
    # Only the discovery study enters the selection rule and its displayed test.
    eligible = profiles[profiles.study.eq(study) & profiles.group.isin([first, second])].copy()
    eligible = eligible[~eligible.tissue.str.lower().isin(UNSPECIFIED)]
    eligible = eligible[eligible.groupby("tissue").group.transform("nunique") == 2]
    others = profiles[profiles.study != study]
    both = pd.concat([eligible, others], ignore_index=True)
    groups = sorted(set(both.group) - {first, second}) + [first, second]
    color = {first: "#4264ab", second: "#cb4536"}
    for j, name in enumerate(groups[:-2]):
        color[name] = PALETTE[(j + 2) % len(PALETTE)]
    meta = both.drop_duplicates("sample").set_index("sample")
    meta["rank"] = meta.group.map({name: j for j, name in enumerate(groups)})
    meta["order"] = meta.study.map({name: j for j, name in enumerate(cohorts)})
    meta = meta.sort_values(["order", "rank", "tissue", "sample"])
    meta[["study", "group", "tissue"]].to_csv(dest / "cross_study_columns.tsv", sep="\t")
    result.to_csv(dest / "discovery_selection.tsv", sep="\t", float_format="%.12g")
    with plt.rc_context({"font.size": 9, "pdf.fonttype": 42, "text.parse_math": False}):
        for j in range(0, len(union), 40):
            heatmaps(both, union.iloc[j : j + 40], meta, cohorts, color, dest, j // 40 + 1)
        if not len(common):
            return f"No factor passes both adjusted tests in {study}"
        order = chosen[chosen.contrast == "Residual"].set_index("factor").estimate
        common = common.loc[order.loc[common.index].sort_values().index]
        for j in range(0, len(common), 10):
            violins(
                both, common.iloc[j : j + 10], cohorts, [first, second], color, dest, j // 10 + 1
            )
    return None


def heatmaps(data, sig, meta, cohorts, color, dest, page):
    from matplotlib.colors import to_rgb

    fig, axes = plt.subplots(1, 2, figsize=(14, max(3, 2 + len(sig) * 0.22)), layout="constrained")
    stripe = np.array([to_rgb(color[x]) for x in meta.group])
    keys = meta[["study", "group"]].drop_duplicates()
    for ax, var in zip(axes, ["Observed", "Residual"]):
        matrix = data.pivot(index="factor", columns="sample", values=var.lower()).loc[
            sig.index, meta.index
        ]
        d = matrix.to_numpy(dtype=float, copy=True)
        for study in cohorts:
            use = meta.study.eq(study).to_numpy()
            d[:, use] -= d[:, use].mean(axis=1, keepdims=True)
        image = ax.imshow(d, cmap=DIVERGE, vmin=-5, vmax=5, interpolation="none", aspect="auto")
        for study in cohorts:
            loc = np.flatnonzero(meta.study.eq(study).to_numpy())
            if loc[0]:
                ax.axvline(loc[0] - 0.5, c="white", lw=2.5)
            if len(loc) / len(meta) > 0.13:
                ax.text(
                    loc.mean(),
                    1.01 + min(0.04, 0.38 / len(sig)),
                    f"{study} ({len(loc)})",
                    transform=ax.get_xaxis_transform(),
                    size=8,
                    ha="center",
                    va="bottom",
                    weight="bold",
                )
        ax.set_yticks(
            np.arange(len(sig)), [f"{factor} {stars(q)}" for factor, q in sig[var].items()]
        )
        ax.set_xticks([])
        ax.tick_params(length=0)
        ax.set_title(var + " site minus flank", weight="bold", loc="left", pad=29)
        track = ax.inset_axes([0, 1.0, 1, min(0.04, 0.38 / len(sig))])
        track.imshow(stripe[None, :, :], aspect="auto", interpolation="nearest")
        track.set_axis_off()
        ax.set_xlim(-0.5, len(meta) - 0.5)
        for edge in ax.spines.values():
            edge.set_visible(False)
    handles = [
        Patch(facecolor=color[g], label=f"{s} · {g} ({((meta.study==s)&(meta.group==g)).sum()})")
        for s, g in keys.itertuples(index=False)
    ]
    axes[0].legend(
        handles=handles,
        ncol=min(3, len(handles)),
        loc="upper left",
        bbox_to_anchor=(0, -0.03),
        frameon=False,
        fontsize=8,
    )
    axes[1].set_xlabel(f"Adjusted tests in {cohorts[0]}")
    fig.colorbar(image, ax=axes, shrink=0.7, label="Centered within study (percentage points)")
    save(fig, dest, f"cross_study_heatmap_{page}")


def violins(data, selected, cohorts, labels, color, dest, page):
    fig, axes = plt.subplots(
        1, len(selected), sharey=True, squeeze=False, figsize=(max(5, len(selected) * 1.48), 4.8)
    )
    keys = []
    rng = np.random.default_rng(271)
    for i, (factor, row) in enumerate(selected.iterrows()):
        ax = axes[0, i]
        z = data[data.factor == factor]
        for s, study in enumerate(cohorts):
            marker = ["o", "D", "s", "^", "v", "P", "X"][s % 7]
            for j, label in enumerate(labels):
                block = z[z.study.eq(study) & z.group.eq(label)]
                x = j * 1.5
                values = block.residual.to_numpy()
                c = color[label]
                if s == 0:
                    if len(values) >= 3 and np.ptp(values) > 0:
                        body = ax.violinplot(values, positions=[x], widths=0.98, showextrema=False)[
                            "bodies"
                        ][0]
                        body.set_facecolor(c)
                        body.set_edgecolor(c)
                        body.set_alpha(0.22)
                    ax.plot(
                        [x - 0.35, x + 0.35], [np.median(values)] * 2, lw=1.1, c="black", zorder=4
                    )
                for mixed, d in block.groupby(block.tissue.str.lower().isin(UNSPECIFIED)):
                    if d.empty:
                        continue
                    if s == 0:
                        xx = x + rng.uniform(-0.21, 0.21, len(d))
                    else:
                        xx = x + 0.56 + rng.uniform(-0.10, 0.10, len(d))
                    ax.scatter(
                        xx,
                        d.residual,
                        s=14 if s == 0 else 22,
                        marker=marker,
                        facecolors="none" if mixed else c,
                        edgecolors=c if mixed else "white",
                        linewidth=0.6,
                        zorder=3,
                    )
                    if i == 0:
                        keys.append(
                            Line2D(
                                [],
                                [],
                                marker=marker,
                                ls="none",
                                color=c,
                                markerfacecolor="none" if mixed else c,
                                markersize=5,
                                label=f"{study} · {label}"
                                + (" (mixed or unknown)" if mixed else "")
                                + f" ({len(d)})",
                            )
                        )
        ax.axhline(0, lw=0.6, color="#6a747f", ls=":", zorder=0)
        ax.set(xlim=(-0.62, 2.4), xticks=[], xlabel=factor)
        ax.set_title(f"q={row.Residual:.2g} {stars(row.Residual)}", size=8)
        ax.spines[["right", "top"]].set_visible(False)
        if i > 0:
            ax.tick_params(left=False)
            ax.spines["left"].set_color("#d0d8dd")
    axes[0, 0].set_ylabel("Residual (percentage points)")
    axes[0, -1].legend(
        handles=keys, frameon=False, loc="upper left", bbox_to_anchor=(1, 1), fontsize=8
    )
    fig.suptitle(
        "Residuals at factors significant in both comparisons in " + cohorts[0],
        size=11,
        weight="bold",
    )
    fig.subplots_adjust(wspace=0.06, top=0.84)
    save(fig, dest, f"cross_study_violins_{page}")
