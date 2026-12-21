"""Run independent libraries, then compare participants within the requested strata."""

from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from importlib.metadata import version
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory, NamedTemporaryFile

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from .. import __version__
from . import counts, estimates, reference, statistics

COLUMNS = ["sample", "participant", "study", "group", "tissue", "domain", "path"]
CACHE_FORMAT = "counts-v1"


def manifest(args):
    d = pd.read_csv(args.samples, sep="\t", dtype=str, keep_default_na=False)
    if d.empty or set(d) != set(COLUMNS):
        raise ValueError("Expected exactly these manifest columns: " + ", ".join(COLUMNS))
    for k in COLUMNS[:-1]:
        if (
            d[k].str.strip().ne(d[k]).any()
            or not d[k].str.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.+ -]{0,79}").all()
        ):
            raise ValueError(f"Use short nonempty codes in {k}")
    if d["sample"].duplicated().any() or d.study.eq("Pooled").any():
        raise ValueError("Use unique sample codes and reserve Pooled for combined tests")
    if not d.domain.isin(["blood", "cns"]).all():
        raise ValueError("Use blood or cns for domain")
    files = []
    for row in d.itertuples():
        path = (args.samples.resolve().parent / Path(row.path).expanduser()).resolve()
        if not path.is_file() or path.stat().st_size == 0:
            raise ValueError(f"Missing or empty input for {row.sample}")
        if path.suffix.lower() != ".bam" and (
            row.domain != "blood" or not path.name.endswith((".tsv", ".tsv.gz", ".parquet"))
        ):
            raise ValueError(f"Unsupported input for {row.sample}")
        files.append(path)
    if len({(p.stat().st_dev, p.stat().st_ino) for p in files}) != len(d):
        raise ValueError("Do not enter the same library twice")
    d["path"] = files
    blood = d[d.domain == "blood"]
    for pair in [args.contrast, args.cell_contrast]:
        if pair:
            if len(set(pair)) != 2 or not set(pair).issubset(blood.group):
                raise ValueError("Choose two distinct group labels present in blood samples")
            subset = blood[blood.group.isin(pair)]
            if subset.duplicated(["study", "participant"]).any():
                raise ValueError(
                    "Supply one sample per participant per study for group comparisons"
                )
            if args.pooled and subset.participant.duplicated().any():
                raise ValueError(
                    "Pooled analyses need independent participant codes across studies"
                )
    if args.discovery and (not args.contrast or args.discovery not in set(blood.study)):
        raise ValueError("--discovery needs --contrast and a blood study name in the manifest")
    if args.pooled and not args.contrast:
        raise ValueError("--pooled requires --contrast")
    return d


def initialize(path):
    global REF, DESIGN, LIMIT
    LIMIT = threadpool_limits(limits=1)
    REF = reference.load(path)
    DESIGN = estimates.design(REF)


def cached(row, folder):
    path = row["path"]
    digest = reference.sha256(path)
    cache_version = CACHE_FORMAT if row["domain"] == "blood" else "brain-v1"
    key = f"{cache_version}-{reference.SHA256[:12]}-{row['domain']}-{digest}"
    dest = folder / (key + ".npz")
    receipt = folder / (key + ".sha256")
    if dest.exists() and receipt.exists() and receipt.read_text().strip() == reference.sha256(dest):
        with np.load(dest, allow_pickle=False) as data:
            return dict(data), digest
    z = counts.count_sample(path, row["domain"], REF)
    if reference.sha256(path) != digest:
        raise ValueError("Input changed while processing " + row["sample"])
    with NamedTemporaryFile(dir=folder, delete=False) as fp:
        tmp = Path(fp.name)
        try:
            np.savez_compressed(fp, **z)
            fp.close()
            tmp.replace(dest)
        finally:
            tmp.unlink(missing_ok=True)
    receipt.write_text(reference.sha256(dest) + "\n")
    return z, digest


def broad(cell, parent):
    if parent in ("CD4 T cell", "CD8 T cell"):
        return "T"
    if parent in ("Granulocyte", "Monocyte"):
        return "Myeloid"
    return {"B cell": "B", "NK cell": "NK", "Erythroid progenitor": "Erythroid"}.get(parent, parent)


def process(job):
    row, folder = job
    try:
        z, digest = cached(row, folder)
    except (ValueError, OSError) as e:
        raise ValueError(f"{row['sample']} could not be processed. {e}") from e
    meta = {k: row[k] for k in COLUMNS[:-1]}
    cells = []
    reports = []
    factors = None
    blood = row["domain"] == "blood"
    for panel in ["Blood17"] if blood else counts.BRAINS:
        if blood:
            pred, qc = estimates.blood(z, REF)
            names = REF["classes"]
            labels = names
            lineage = [broad(a, b) for a, b in zip(names, REF["parent"])]
            if pred:
                factors = pd.DataFrame(
                    {**meta, **estimates.contrasts(z, REF, DESIGN, pred["fraction"])}
                )
        else:
            pred, qc = estimates.brain(
                z, REF, panel, row["order"] + 1000 * counts.BRAINS.index(panel)
            )
            names, labels = REF[panel + "_ids"], REF[panel + "_labels"]
            lineage = [
                {
                    "Exc": "Neuronal",
                    "Inh": "Neuronal",
                    "Astro": "Glial",
                    "Oligo": "Glial",
                    "OPC": "Glial",
                    "Endo": "Vascular",
                    "Micro": "Microglial",
                }.get(k, "")
                for k in names
            ]
        if pred is not None and (
            not np.isclose(pred["fraction"].sum(), 1) or np.min(pred["fraction"]) < 0
        ):
            raise ArithmeticError(f"Invalid composition for {row['sample']}")
        reports.append(
            {
                **meta,
                "panel": panel,
                "status": "assessable" if pred else "insufficient_coverage",
                **qc,
                "genome_calls": int(z["total"]),
                "input_sha256": digest,
                "source_format": "bam" if row["path"].suffix.lower() == ".bam" else "counts",
            }
        )
        cells.append(
            pd.DataFrame(
                {
                    **meta,
                    "panel": panel,
                    "state": names,
                    "cell_type": labels,
                    "lineage": lineage,
                    **(
                        pred
                        if pred is not None
                        else dict.fromkeys(
                            (
                                ("fraction", "encoder", "bayesian", "nnls")
                                if blood
                                else (
                                    "fraction",
                                    "lower90",
                                    "upper90",
                                    "positive_recovery_p90_error",
                                    "stable",
                                )
                            ),
                            np.nan,
                        )
                    ),
                }
            )
        )
    print(
        f"{row['sample']} / " + ", ".join(r["panel"] + " " + r["status"] for r in reports),
        flush=True,
    )
    return reports, pd.concat(cells, ignore_index=True), factors, z["embedding"]


@contextmanager
def locked(out):
    import fcntl

    out.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (out / ".cohort.lock").open("a") as fd:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("A cohort run already uses this directory") from None
        yield


def write_results(args, results, dest):
    from .plots import draw

    qc = pd.DataFrame([row for report, _, _, _ in results for row in report])
    cells = pd.concat([d for _, d, _, _ in results], ignore_index=True)
    tf = [d for _, _, d, _ in results if d is not None]
    if qc.groupby("input_sha256")["sample"].nunique().max() > 1:
        raise ValueError("Identical library contents detected under different sample codes")
    tables = {"qc": qc, "fractions": cells}
    lineage = (
        cells[cells.lineage != ""]
        .groupby(["sample", "panel", "lineage"], sort=False)
        .fraction.sum(min_count=1)
    )
    tables["lineages"] = lineage.reset_index()
    notes = []
    if tf:
        factors = pd.concat(tf, ignore_index=True)
        tables["factor_profiles"] = factors
        if args.contrast:
            tests, audit, notes = statistics.factor_tests(
                factors, args.contrast, args.permutations, args.seed, args.pooled
            )
            tables["factor_coverage"] = audit.reset_index()
            if len(tests):
                tables["factor_tests"] = tests
    elif args.contrast:
        notes.append("No blood libraries passed coverage checks")
    if args.cell_contrast:
        tests = statistics.cell_tests(cells, args.cell_contrast)
        if len(tests):
            tables["cell_tests"] = tests
        else:
            notes.append("A cell comparison needs two assessable participants per group")
    from .embedding import joint

    if len(results) >= 2:
        meta = qc.drop_duplicates("sample")[COLUMNS[:-1]].reset_index(drop=True)
        positions, overlaps = joint(meta, np.stack([z[-1] for z in results]))
        tables["region_overlap"] = overlaps
        if len(positions):
            tables["embedding"] = positions
        else:
            notes.append("Too few comparable samples for a t-SNE map")
    for k, table in tables.items():
        table.to_csv(dest / (k + ".tsv"), index=False, sep="\t", float_format="%.12g", na_rep="NA")
    if args.discovery:
        from .comparison import transfer

        if "factor_tests" in tables:
            note = transfer(tables["factor_profiles"], tables["factor_tests"], args.discovery, dest)
            if note:
                notes.append(note)
        else:
            notes.append("No eligible discovery comparison")
    draw(tables, dest)
    receipt = dict(
        version=__version__,
        reference_sha256=reference.SHA256,
        packages={
            k: version(k)
            for k in (
                "scipy",
                "numpy",
                "matplotlib",
                "pandas",
                "pysam",
                "scikit-learn",
                "pyarrow",
                "threadpoolctl",
            )
        },
        sample_count=int(qc["sample"].nunique()),
        contrast=args.contrast,
        discovery=args.discovery,
        pooled=args.pooled,
        cell_contrast=args.cell_contrast,
        seed=args.seed,
        permutations=args.permutations,
        notes=notes,
        outputs={f.name: reference.sha256(f) for f in sorted(dest.iterdir())},
    )
    (dest / "run.json").write_text(json.dumps(receipt, indent=2) + "\n")
    for note in notes:
        print(note)


def analyze(args):
    frame = manifest(args)
    if args.dry_run:
        if args.model:
            reference.check(args.model)
        print(f"Checked paths and metadata for {len(frame)} samples")
        return
    path = reference.resolve(args.model)
    out = args.outdir.resolve()
    cache = out / "counts"
    dest = out / "results"
    with locked(out):
        if dest.exists() and (dest.is_symlink() or not (dest / "run.json").is_file()):
            raise ValueError("Use a new output folder or a previous cohort run")
        cache.mkdir(exist_ok=True, mode=0o700)
        order = {
            name: i for i, name in enumerate(sorted(frame.loc[frame.domain == "cns", "sample"]))
        }
        jobs = [
            (dict(row, order=order.get(row["sample"])), cache)
            for row in frame.to_dict(orient="records")
        ]
        with ProcessPoolExecutor(
            min(args.jobs, len(jobs)), initializer=initialize, initargs=(path,)
        ) as pool:
            results = list(pool.map(process, jobs))
        with TemporaryDirectory(dir=out) as tmp:
            fresh = Path(tmp) / "results"
            fresh.mkdir(mode=0o700)
            write_results(args, results, fresh)
            if dest.exists():
                old = out / "history"
                old.mkdir(mode=0o700, exist_ok=True)
                backup = old / Path(tmp).name
                dest.rename(backup)
            try:
                fresh.rename(dest)
            except OSError:
                if not dest.exists() and "backup" in locals():
                    backup.rename(dest)
                raise
    print(f"Results written to {dest}")
