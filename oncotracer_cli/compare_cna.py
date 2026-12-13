"""Compare broad relative depth against explicitly designated controls.

This secondary analysis uses the raw counts, including regions that were
neutral after segmentation. It never edits a project's primary calls.
"""

import csv
import gzip
import hashlib
import math
from collections import defaultdict
from pathlib import Path
from statistics import median

from .broad_cna import _arms
from .cna_evidence_guard import ReadSupport, _tsv
from .runtime import OncoTracerError, atomic_write_json, runtime_root

WINDOW = 20_000_000
MIN_CONTROLS = 5
MARGINS = {"arm": 0.30, "window": 0.20}
BLOCK_MARGIN = 0.15
BLOCKS = ("qtr1", "qtr2", "qtr3", "qtr4", "odd", "even")


def regions(arms):
    """Use the same GRCh38 coordinates for every library, regardless of depth."""
    for chrom in map(str, range(1, 23)):
        bounds = arms[chrom]
        end = bounds["q"][1]
        # Acrocentric short arms have too little uniquely mappable sequence.
        if chrom in ("13", "14", "15", "21", "22"):
            yield "arm", chrom + "q", chrom, *bounds["q"]
        else:
            for arm in ("p", "q"):
                yield "arm", chrom + arm, chrom, *bounds[arm]
        for start in range(1, end - WINDOW + 2, WINDOW):
            yield "window", f"{chrom}:{start}-{start + WINDOW - 1}", chrom, start, start + WINDOW - 1


def measure(model, region):
    """Count only complete bins. Missing or poorly covered sequence stays unknown."""
    scale, name, chrom, start, end = region
    targets, matched, _ = model.matched(chrom)
    size = sum(start <= b["start"] and b["end"] <= end for b in targets)
    bins = [b for b in matched if start <= b["start"] and b["end"] <= end]
    bases = sum(b["end"] - b["start"] + 1 for b in bins)
    obs = sum(b["reads"] for b in bins)
    # Keep control contrasts reproducible across Python summation algorithms.
    exp = math.fsum(b["expected"] for b in bins)
    data = dict(
        scale=scale,
        region=name,
        chrom=chrom,
        start=start,
        end=end,
        observed_reads=obs,
        expected_reads=exp,
        usable_bins=len(bins),
        covered_bases=bases,
        log2_raw=None,
        **dict.fromkeys(BLOCKS),
    )
    if (
        model.total < 5000
        or len(model.chromosomes) < 10
        or len(model.bins) < 100
        or len(bins) < max(10, 0.8 * size)
        or min(obs, exp) < 100
        or bases < max(5_000_000, 0.60 * (end - start + 1))
    ):
        return data
    data["log2_raw"] = math.log2(obs / exp)
    # Neither alternating bins nor contiguous quarters are independent replicates.
    parts = [bins[i * len(bins) // 4 : (i + 1) * len(bins) // 4] for i in range(4)]
    for label, part in zip(BLOCKS, [*parts, bins[::2], bins[1::2]]):
        a = sum(b["reads"] for b in part)
        b = math.fsum(b["expected"] for b in part)
        if min(a, b) >= 20:
            data[label] = math.log2(a / b)
    return data


def assess(values, controls):
    """Subtract the regional control median and require consistent direction."""
    row = dict(
        values,
        control_n=0,
        log2_control=None,
        log2_relative=None,
        control_max_deviation=None,
        threshold=None,
        quarters_supported=None,
        decision="insufficient",
        reason="incomplete_depth",
    )
    # Block columns in the output always contain centered values.
    row.update(dict.fromkeys(BLOCKS))
    fields = ("log2_raw", *BLOCKS)
    baseline = [
        c for c in controls if c["sample"] != row["sample"] and all(c[k] is not None for k in fields)
    ]
    row["control_n"] = len(baseline)
    if any(values[k] is None for k in fields):
        return row
    if len(baseline) < MIN_CONTROLS:
        row["reason"] = "too_few_controls"
        return row
    center = {k: median(c[k] for c in baseline) for k in fields}
    # A region that varies between controls has to clear its own higher bar.
    noise = max(
        abs(c["log2_raw"] - median(other["log2_raw"] for other in baseline if other is not c))
        for c in baseline
    )
    threshold = max(MARGINS[row["scale"]], noise)
    diff = row["log2_raw"] - center["log2_raw"]
    sign = 1 if diff > 0 else -1
    for k in BLOCKS:
        row[k] = values[k] - center[k]
    support = sum(sign * row[k] >= BLOCK_MARGIN for k in BLOCKS[:4])
    row.update(
        control_max_deviation=noise,
        log2_control=center["log2_raw"],
        log2_relative=diff,
        threshold=threshold,
        quarters_supported=support,
        decision="rejected",
        reason="below_threshold",
    )
    if abs(diff) < threshold:
        return row
    if support < 3 or min(sign * row["odd"], sign * row["even"]) < BLOCK_MARGIN:
        row["reason"] = "inconsistent_bins"
        return row
    row.update(decision="gain" if diff > 0 else "loss", reason="control_supported_arm")
    return row


def require_neighbors(rows):
    """The sensitive cutoff applies only to runs of at least two adjacent windows."""
    hits = {
        (r["sample"], r["chrom"], r["start"], r["decision"])
        for r in rows
        if r["scale"] == "window" and r["decision"] in ("gain", "loss")
    }
    for r in rows:
        if r["scale"] != "window" or r["decision"] not in ("gain", "loss"):
            continue
        if any(
            (r["sample"], r["chrom"], r["start"] + step, r["decision"]) in hits
            for step in (-WINDOW, WINDOW)
        ):
            r["reason"] = "adjacent_windows"
        else:
            r.update(decision="rejected", reason="isolated_window")


def compare(manifest, cytoband):
    """Process one matrix at a time. Keep only the per-region summaries."""
    groups = defaultdict(list)
    samples = set()
    with manifest.open(encoding="utf-8-sig", newline="") as handle:
        records = csv.DictReader(handle, delimiter="\t")
        if records.fieldnames != ["sample", "role", "counts"]:
            raise OncoTracerError("Expected TSV columns: sample, role, counts")
        for record in records:
            name, role, path = (record[k] for k in records.fieldnames)
            if (
                not name
                or not name.isprintable()
                or name != name.strip()
                or name in samples
                or role not in ("normal", "tumor")
                or not path
                or None in record
            ):
                raise OncoTracerError(f"Invalid or duplicate sample on manifest line {records.line_num}")
            samples.add(name)
            groups[(manifest.parent / path).resolve()].append((name, role))
    if sum(role == "normal" for group in groups.values() for _, role in group) < MIN_CONTROLS:
        raise OncoTracerError(f"Include at least {MIN_CONTROLS} independent normal controls")
    panel = list(regions(_arms(cytoband)))
    summaries = defaultdict(list)
    grid = None
    signatures = set()
    for path, group in groups.items():
        with gzip.open(path, "rt") as handle:
            reader = csv.DictReader(handle, delimiter="\t")
            keys = ("chromosome", "start", "end", "gc", "mappability", "bases")
            names = reader.fieldnames or []
            if len(names) != len(set(names)) or not set(keys).issubset(names):
                raise OncoTracerError("Expected a QDNAseq broad_cna_counts.tsv.gz matrix")
            table = list(reader)
        if not table or any(None in r or None in r.values() for r in table):
            raise OncoTracerError("Empty or malformed count matrix")
        fingerprint = hashlib.sha256()
        for r in table:
            fingerprint.update(("\t".join(r[k] for k in keys) + "\n").encode())
        if grid is not None and grid != fingerprint.digest():
            raise OncoTracerError("All matrices must use the same ordered GRCh38 bins and annotations")
        grid = fingerprint.digest()
        for name, role in group:
            key = "sample:" + name
            if key not in names:
                raise OncoTracerError(f"No raw count column for {name}")
            model = ReadSupport((dict(r, reads=r[key]) for r in table), sample_role=role)
            # Don't allow the same reads under aliases to lower the control threshold.
            if model.total >= 5000:
                signature = hashlib.sha256()
                for b in model.bins:
                    signature.update(f"{b['chromosome']}:{b['start']}:{b['reads']}\n".encode())
                if signature.digest() in signatures:
                    raise OncoTracerError(f"Repeated count profile for {name}")
                signatures.add(signature.digest())
            for region in panel:
                summaries[region].append(dict(sample=name, role=role, **measure(model, region)))
    out = []
    for records in summaries.values():
        controls = [r for r in records if r["role"] == "normal"]
        out.extend(assess(r, controls) for r in records)
    require_neighbors(out)
    return out


def run(args):
    root = runtime_root()
    try:
        rows = compare(args.manifest, root / "bin/cna_codification/resources/hg38.cytoBand.txt.gz")
    except (ValueError, csv.Error, EOFError) as exc:
        raise OncoTracerError(f"Invalid read counts: {exc}") from exc
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    accepted = [r for r in rows if r["decision"] in ("gain", "loss")]
    _tsv(output / "relative_cna_decisions.tsv", rows, list(rows[0]))
    _tsv(output / "relative_cna.tsv", accepted, list(rows[0]))
    from . import __version__

    atomic_write_json(
        output / "relative_cna.json",
        {
            "manifest_sha256": hashlib.sha256(args.manifest.read_bytes()).hexdigest(),
            "version": __version__,
            "schema": "relative-cna-v1",
            "assembly": "GRCh38",
            "coordinates": "1-based, inclusive",
            "window_bp": WINDOW,
            "minimum_controls": MIN_CONTROLS,
            "minimum_log2": MARGINS,
            "block_margin": BLOCK_MARGIN,
            "intervals": len(rows),
            "retained": len(accepted),
            "retained_controls": sum(r["role"] == "normal" for r in accepted),
            "interpretation": "Research use. Arms and windows can overlap. Relative depth cannot establish absolute copy number, somatic origin or clinical significance.",
        },
    )
    print(f"Retained {len(accepted)} relative-depth intervals. See {output / 'relative_cna_decisions.tsv'}")
    return 0


def add_command(subparsers):
    parser = subparsers.add_parser(
        "compare-cna", help="Compare broad QDNAseq read depth with normal controls"
    )
    parser.add_argument(
        "--manifest", type=Path, required=True, help="TSV with sample, role and counts columns"
    )
    parser.add_argument(
        "--output", type=Path, required=True, help="Directory for the separate relative-depth results"
    )
    parser.set_defaults(func=run)
