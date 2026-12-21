"""Cohort plots. Statistical annotations use the complete test family."""

import numpy as np
import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

PALETTE = ["#2c7899", "#dc7551", "#22876c", "#9070ae", "#b59534", "#4e5895", "#bf5c8b", "#4d99ab"]
DIVERGE = LinearSegmentedColormap.from_list(
    "methylation", ["#302a72", "#6684bf", "#fcfcfa", "#ec8976", "#a31720"]
)


def save(fig, dest, name):
    for suffix in ("pdf", "png"):
        fig.savefig(dest / (name + "." + suffix), dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def stars(q):
    return "*" * sum(q < t for t in (0.05, 0.01, 0.001, 0.0001))


def fractions(table, dest):
    for panel, group in table.groupby("panel", sort=False):
        matrix = group.pivot(index="sample", columns="cell_type", values="fraction")
        order = (
            group.drop_duplicates("sample")
            .sort_values(["study", "group", "sample"])["sample"]
            .tolist()
        )
        data = matrix.loc[order] * 100
        name = {"tian": "Tian", "zhou": "Zhou", "Blood17": "Blood and marrow"}[panel]
        for page, first in enumerate(range(0, len(data), 48), 1):
            sub = data.iloc[first : first + 48]
            h = 1.5 + len(sub) * 0.25
            fig, ax = plt.subplots(figsize=(max(8, len(sub.columns) * 0.37), h))
            colors = plt.get_cmap("YlGnBu").with_extremes(bad="#dadfe2")
            im = ax.imshow(
                sub,
                aspect="auto",
                cmap=colors,
                norm=matplotlib.colors.PowerNorm(0.5, vmin=0, vmax=100),
            )
            ax.set_yticks(np.arange(len(sub)), sub.index)
            ax.set_xticks(np.arange(len(sub.columns)), sub.columns, rotation=60, ha="right")
            ax.set_title(name + "   ·   Reference DNA (%)", loc="left", weight="bold")
            ax.tick_params(length=0)
            fig.colorbar(im, ax=ax, shrink=0.8, ticks=[0, 1, 5, 10, 25, 50, 75, 100])
            for j, row in enumerate(sub.to_numpy()):
                if np.isnan(row).all():
                    ax.text(
                        (len(row) - 1) / 2, j, "Insufficient coverage", ha="center", va="center"
                    )
                    continue
                for k, v in enumerate(row):
                    if v >= 1:
                        ax.text(
                            k,
                            j,
                            f"{v:.0f}",
                            ha="center",
                            va="center",
                            fontsize=7,
                            color="white" if v > 34 else "#112332",
                        )
            if panel != "Blood17" and "stable" in group:
                flags = group.pivot(index="sample", columns="cell_type", values="stable").loc[
                    sub.index, sub.columns
                ]
                y, x = np.nonzero(flags.eq(False).to_numpy(dtype=bool))
                if len(x):
                    ax.scatter(
                        x + 0.28, y - 0.29, c="black", s=6, edgecolor="white", lw=0.3, clip_on=False
                    )
                    ax.set_title("• Uncertain", loc="right", size=8)
            save(fig, dest, f"{panel}_fractions_{page}")
            if panel == "zhou":
                continue
            d = group[group["sample"].isin(sub.index)].copy()
            lineage = (
                d.groupby(["sample", "lineage"]).fraction.sum(min_count=1).unstack().loc[sub.index]
                * 100
            )
            fig, ax = plt.subplots(figsize=(max(6, len(sub) * 0.31), 3.6))
            x = np.arange(len(sub))
            base = np.zeros(len(sub))
            for j, k in enumerate(lineage.columns):
                a = lineage[k].fillna(0).to_numpy()
                ax.bar(x, a, bottom=base, color=PALETTE[j % len(PALETTE)], label=k, width=0.85)
                base += a
            for i in np.flatnonzero(base == 0):
                ax.text(i, 50, "Low coverage", ha="center", va="center", rotation=90)
            ax.set(xticks=x, ylim=(0, 100), ylabel="Reference DNA (%)")
            ax.set_xticklabels(sub.index, rotation=65, ha="right")
            ax.legend(loc="upper left", bbox_to_anchor=(1, 1), frameon=False)
            ax.set_title(name, weight="bold", loc="left")
            save(fig, dest, f"{panel}_lineages_{page}")
            is_blood = panel == "Blood17"
            fig, axs = plt.subplots(
                5 if is_blood else 2,
                4,
                figsize=(14, 10 if is_blood else 5),
                sharex=True,
                layout="constrained",
            )
            for j, (cell, col) in enumerate(d.groupby("cell_type")):
                ax = axs.flat[j]
                row = col.set_index("sample").loc[sub.index]
                ax.bar(x, lineage[row.lineage.iloc[0]], color="#dce2e7")
                ax.bar(x, row.fraction * 100, color=PALETTE[j % len(PALETTE)], width=0.7)
                if is_blood:
                    ax.scatter(x, row.nnls * 100, c="black", s=9, zorder=3)
                elif "lower90" in row:
                    ax.vlines(x, row.lower90 * 100, row.upper90 * 100, lw=1, color="#222222")
                ax.set_title(cell, loc="left", weight="bold", size=10)
                if j % 4 == 0:
                    ax.set_ylabel("DNA (%)")
                ax.set_xticks(x, sub.index, rotation=90, fontsize=6)
                if j >= (13 if is_blood else 3):
                    ax.tick_params(labelbottom=True)
            if not is_blood:
                axs.flat[7].set_axis_off()
                axs.flat[7].legend(
                    handles=[
                        Patch(color="#dce2e7", label="Lineage"),
                        Patch(color=PALETTE[0], label="Tian cell type"),
                        Line2D([], [], color="black", label="90% read interval"),
                    ],
                    frameon=False,
                )
                save(fig, dest, f"tian_comparison_{page}")
                continue
            for ax in axs.flat[17:]:
                ax.set_axis_off()
            axs.flat[18].legend(
                handles=[
                    Patch(color="#dce2e7", label="Lineage"),
                    Patch(color=PALETTE[0], label="Cell type (EB50)"),
                    Line2D([], [], ls="none", color="black", marker="o", label="NNLS"),
                ],
                frameon=False,
            )
            save(fig, dest, f"blood_comparison_{page}")


FACTOR_TITLE = {
    "Observed": "Measured = site minus flanks",
    "Residual": "Residual = measured minus expected",
}


def factor_plots(table, tests, dest):
    for number, (study, block) in enumerate(tests.groupby("study", sort=False), 1):
        pair = block.iloc[0]
        d = table[table.group.isin([pair["first"], pair["second"]])].copy()
        if study != "Pooled":
            d = d[d.study == study]
        d = d[~d.tissue.str.lower().isin(["mixed", "unknown", "unspecified"])]
        d = d[d.groupby(["study", "tissue"]).group.transform("nunique") == 2]
        sig = block.loc[block.q < 0.05]
        shared = sig.groupby("factor").size()
        names = block[block.contrast == "Observed"].sort_values("estimate").factor
        show = names[names.isin(sig.factor)].tolist()
        common = sig[
            (sig.contrast == "Residual") & sig.factor.isin(shared[shared == 2].index)
        ].sort_values("estimate")
        order = [
            s
            for g in [pair["first"], pair["second"]]
            for s in d[d.group == g].sort_values(["study", "tissue", "sample"])["sample"].unique()
        ]
        n = int(pair.n_first)
        if not show:
            continue
        for page, start in enumerate(range(0, len(show), 45), 1):
            factors = show[start : start + 45]
            fig, axes = plt.subplots(
                1, 2, figsize=(13, max(3, 0.24 * len(factors) + 1.3)), layout="constrained"
            )
            for ax, var in zip(axes, ["Observed", "Residual"]):
                data = d.pivot(index="factor", columns="sample", values=var.lower()).loc[
                    factors, order
                ]
                vals = data.to_numpy(copy=True)
                vals -= vals.mean(axis=1)[:, None]
                image = ax.imshow(
                    vals, vmin=-5, vmax=5, cmap=DIVERGE, aspect="auto", interpolation="none"
                )
                ax.axvline(n - 0.5, color="white", lw=2)
                q = block[block.contrast == var].set_index("factor").q
                ax.set_yticks(
                    range(len(factors)), [name + " " + stars(q[name]) for name in factors]
                )
                ax.set_xticks(
                    [(n - 1) / 2, (len(order) + n - 1) / 2],
                    [f"{pair['first']} ({n})", f"{pair['second']} ({len(order)-n})"],
                )
                ax.set_title(FACTOR_TITLE[var], weight="bold")
            fig.suptitle(study, weight="bold")
            fig.colorbar(
                image, ax=axes, shrink=0.65, label="Difference from row mean (pp)"
            )
            save(fig, dest, f"factor_heatmap_{number}_{page}")
        for page, start in enumerate(range(0, len(common), 12), 1):
            chosen = common.iloc[start : start + 12]
            fig, ax = plt.subplots(figsize=(max(5, len(chosen) * 1.4), 4))
            for i, row in enumerate(chosen.itertuples()):
                for j, label in enumerate([pair["first"], pair["second"]]):
                    vals = d[(d.group == label) & (d.factor == row.factor)].residual.to_numpy()
                    x = i + (j - 0.5) * 0.39
                    if len(vals) >= 3 and np.ptp(vals) > 0:
                        v = ax.violinplot(vals, positions=[x], widths=0.35, showextrema=False)
                        v["bodies"][0].set_facecolor(PALETTE[j])
                    ax.scatter(
                        x + np.random.default_rng(i * 2 + j).uniform(-0.08, 0.08, len(vals)),
                        vals,
                        c=PALETTE[j],
                        s=14,
                        edgecolor="white",
                        lw=0.35,
                        label=label if i == 0 else None,
                        zorder=3,
                    )
                    ax.plot(
                        [x - 0.13, x + 0.13], [np.median(vals)] * 2, c="black", lw=1.3, zorder=4
                    )
                ax.text(
                    i,
                    1.02,
                    f"q={row.q:.2g} {stars(row.q)}",
                    ha="center",
                    transform=ax.get_xaxis_transform(),
                    size=8,
                )
            ax.axhline(0, color="#89969d", lw=0.7, ls="--", zorder=0)
            ax.set(
                xticks=np.arange(len(chosen)),
                xticklabels=chosen.factor,
                ylabel="Measured minus expected (pp)",
            )
            ax.legend(frameon=False, loc="upper left", bbox_to_anchor=(1, 1), title=study)
            save(fig, dest, f"factor_violins_{number}_{page}")


def draw(tables, dest):
    with plt.rc_context(
        {
            "font.size": 9,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "pdf.fonttype": 42,
            "text.parse_math": False,
        }
    ):
        fractions(tables["fractions"], dest)
        if "embedding" in tables:
            fig, ax = plt.subplots(figsize=(7, 5))
            for j, (key, d) in enumerate(
                tables["embedding"].query("included").groupby(["study", "group"])
            ):
                ax.scatter(d.x, d.y, label=" · ".join(key), color=PALETTE[j % len(PALETTE)], s=35)
                if len(tables["embedding"]) <= 30:
                    for r in d.itertuples():
                        ax.annotate(
                            r.sample, (r.x, r.y), xytext=(3, 4), textcoords="offset points", size=7
                        )
            ax.set(xlabel="t-SNE 1", ylabel="t-SNE 2")
            ax.legend(loc="upper left", bbox_to_anchor=(1, 1), frameon=False)
            save(fig, dest, "methylation_map")
        if "factor_tests" in tables:
            factor_plots(tables["factor_profiles"], tables["factor_tests"], dest)
        if "cell_tests" in tables:
            for j, (study, d) in enumerate(tables["cell_tests"].groupby("study"), 1):
                d = d.sort_values("p")
                fig, ax = plt.subplots(figsize=(7, 6))
                ax.axvline(0, c="#82939a", lw=0.8)
                ax.scatter(d.estimate, np.arange(len(d)), color=PALETTE[0])
                ax.set_yticks(
                    np.arange(len(d)), [r.cell_type + " " + stars(r.q) for r in d.itertuples()]
                )
                ax.invert_yaxis()
                ax.set_xlabel(
                    f"{d['first'].iloc[0]} minus {d['second'].iloc[0]} (percentage points)"
                )
                ax.set_title(study, loc="left", weight="bold")
                save(fig, dest, f"cell_contrast_{j}")
                cell_panels(tables["fractions"], d, study, j, dest)


def cell_panels(table, tests, study, number, dest):
    """Show observed distributions alongside the mean and sample SD."""
    table = table[(table.study == study) & (table.panel == "Blood17") & table.fraction.notna()]
    pair = tests.iloc[0][["second", "first"]].tolist()
    tissue = sorted(table.loc[table.group.isin(pair), "tissue"].unique())
    shapes = dict(zip(tissue, ("osD^vPhX*" * len(tissue))))
    rng = np.random.default_rng(71)
    for page, start in enumerate(range(0, len(tests), 9), 1):
        block = tests.iloc[start : start + 9]
        cols = min(len(block), 3)
        rows = (len(block) + cols - 1) // cols
        fig, axes = plt.subplots(
            rows, cols, figsize=(3.5 * cols, 2.9 * rows), squeeze=False, layout="constrained"
        )
        for panel, (_, row) in enumerate(block.iterrows()):
            ax = axes.flat[panel]
            for j, group in enumerate(pair):
                d = table[(table.cell_type == row.cell_type) & (table.group == group)]
                a = d.fraction.to_numpy() * 100
                ax.bar(
                    j,
                    a.mean(),
                    yerr=a.std(ddof=1),
                    width=0.53,
                    color=matplotlib.colors.to_rgba(PALETTE[j], 0.45),
                    edgecolor="black",
                    linewidth=1.4,
                    capsize=4,
                    error_kw={"elinewidth": 1.25, "capthick": 1.25},
                )
                for name, g in d.groupby("tissue"):
                    ax.scatter(
                        j + rng.uniform(-0.24, 0.24, len(g)),
                        g.fraction * 100,
                        marker=shapes[name],
                        c=PALETTE[j],
                        edgecolor="black",
                        lw=0.55,
                        s=24,
                        zorder=4,
                        clip_on=False,
                    )
            title = (
                f"P = {row.p:.3g}    q = {row.q:.3g}"
                if np.isfinite(row.p)
                else "Constant fractions"
            )
            ax.set_title(row.cell_type + "\n" + title, loc="left", size=10, weight="bold")
            ax.set(xticks=[0, 1], xticklabels=pair, xlim=(-0.55, 1.55), ylabel="Reference DNA (%)")
            ax.spines[["left", "bottom"]].set_linewidth(1.2)
        for ax in axes.flat[len(block) :]:
            ax.set_visible(False)
        axes.flat[min(len(block) - 1, cols - 1)].legend(
            handles=[
                Line2D([], [], ls="none", color="black", marker=m, label=k)
                for k, m in shapes.items()
            ],
            frameon=False,
            loc="upper left",
            bbox_to_anchor=(1, 1),
        )
        fig.suptitle(study + "   ·   Mean and standard deviation", weight="bold", size=11)
        save(fig, dest, f"blood_groups_{number}_{page}")
