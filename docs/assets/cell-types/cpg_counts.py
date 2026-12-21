"""Export one blood or marrow modBAM to OncoTracer v8 CpG counts."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from oncotracer_cli.cohort import counts, reference


def export(bam, output, model=None):
    if output.suffix != ".parquet":
        raise ValueError("Use a .parquet output name")
    if output.exists():
        raise FileExistsError(f"Choose a new output name. {output} already exists.")

    # The released reference supplies the forward C of every indexed GRCh38 CpG.
    ref = reference.load(reference.resolve(model))
    grid, lengths = ref["grid"], ref["lengths"]
    totals = np.zeros((3, len(grid)), dtype=np.int64)
    for key, m, h, _ in counts.bam_calls(bam, lengths):
        index, keep = counts.matched(grid, key)
        index, m, h = index[keep], m[keep], h[keep]
        # Match the v8 binding-region rule. Ambiguous calls add no depth.
        if np.any((m >= 205) & (h >= 205)):
            raise ValueError("Conflicting 5mC and 5hmC probabilities in BAM")
        for column, mask in zip(totals, (m + h <= 50, m >= 205, h >= 205)):
            np.add.at(column, index[mask], 1)

    rows = 0
    with TemporaryDirectory(dir=output.parent) as folder:
        tmp = Path(folder) / "counts.parquet"
        schema = pa.schema([(key, pa.int64()) for key in ("chrom", "start", "depth", "m", "h")])
        with pq.ParquetWriter(tmp, schema, compression="zstd") as writer:
            for start in range(0, len(grid), 500_000):
                block = slice(start, start + 500_000)
                unmodified, mc, hmc = totals[:, block]
                depth = unmodified + mc + hmc
                keep = depth > 0
                if not keep.any():
                    continue
                if depth.max() > 2**31 - 1:
                    raise ValueError("Depth exceeds the v8 input limit")
                chrom, pos = np.divmod(grid[block][keep], counts.BASE)
                writer.write_table(
                    pa.table([chrom, pos, depth[keep], mc[keep], hmc[keep]], schema=schema)
                )
                rows += len(pos)
        if not rows:
            raise ValueError(
                "No confident calls at reference CpGs. Check alignment and MM/ML tags."
            )
        tmp.chmod(0o600)
        output.hardlink_to(tmp)
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "bam", type=Path, help="Coordinate-sorted GRCh38 BAM with 5mC and 5hmC calls"
    )
    parser.add_argument("output", type=Path, help="New .parquet file")
    parser.add_argument("--model", type=Path, help="Local OncoTracer v1 reference for offline use")
    args = parser.parse_args()
    try:
        rows = export(args.bam, args.output, args.model)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(f"Wrote {rows:,} covered CpGs to {args.output}")
