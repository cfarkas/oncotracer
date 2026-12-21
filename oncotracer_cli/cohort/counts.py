"""Stream explicit GRCh38 CpG calls. Retain aggregate counts, never read sequences."""

from pathlib import Path

import numpy as np

STEP = 300_000  # 1 kb tiles in one chromosome namespace
BASE = 1_000_000_000
BRAINS = ("tian", "zhou")


def autosome(name):
    name = str(name).removeprefix("chr")
    return int(name) if name.isdigit() and 1 <= int(name) <= 22 else None


def matched(keys, query):
    """Search a sorted array without accidentally accepting out-of-range coordinates."""
    pos = np.searchsorted(keys, query)
    ok = pos < len(keys)
    ok[ok] &= keys[pos[ok]] == query[ok]
    return pos, ok


def bam_calls(path, lengths, batch_names=None):
    """Emit zero-based cytosines on the forward strand, plus both ML bytes."""
    import pysam

    seen = set()
    chunk = []
    count = 0
    with pysam.AlignmentFile(str(path), "rb", threads=2) as bam:
        for chrom, length in zip(bam.references, bam.lengths):
            num = autosome(chrom)
            if num and (num in seen or length != lengths[num - 1]):
                raise ValueError(f"Duplicate or incompatible GRCh38 contig {chrom}")
            seen.add(num)
        previous = (-1, -1)
        for read_id, read in enumerate(bam):
            if read.flag & 3844 or read.mapping_quality < 20:
                continue
            c = autosome(read.reference_name)
            if not c:
                continue
            if (read.reference_id, read.reference_start) < previous:
                raise ValueError("BAM must be coordinate sorted")
            previous = (read.reference_id, read.reference_start)
            mods = read.modified_bases
            if mods is None:
                raise ValueError("Invalid modification tags")
            rev = int(read.is_reverse)
            m, h = (mods.get(("C", rev, code), ()) for code in ("m", "h"))
            if not m and not h:
                continue
            if not m or not h:
                raise ValueError("Both 5mC and 5hmC tags are required")
            q = read.query_qualities
            if q is None:
                continue
            # pysam already maps reverse-strand positions to the stored query.
            # Insertions and clips have no reference position.
            ref = read.get_reference_positions(full_length=True)
            hydrox = dict(h)
            for i, a in m:
                b = hydrox.get(i, -1)
                if a < 0 or b < 0 or q[i] < 20 or q[i] == 255 or ref[i] is None:
                    continue
                chunk.append((c * BASE + ref[i] - rev, a, b, read_id))
                count += 1
            if batch_names is not None:
                batch_names[read_id] = read.query_name
            if len(chunk) >= 150_000:
                yield np.asarray(chunk, dtype=np.int64).T
                chunk.clear()
                if batch_names is not None:
                    batch_names.clear()
        if chunk:
            yield np.asarray(chunk, dtype=np.int64).T
        if not count:
            raise ValueError("No usable paired 5mC and 5hmC probabilities in BAM")


def table_calls(path):
    """Read a sorted, strand-collapsed CpG count table with one row per locus."""
    columns = ["chrom", "start", "depth", "m", "h"]
    if path.suffix == ".parquet":
        import pyarrow.parquet as pq

        with pq.ParquetFile(path) as data:
            batches = data.iter_batches(columns=columns, batch_size=500_000)
            yield from validate_table((b.to_pandas() for b in batches), columns)
    else:
        import pandas as pd

        with pd.read_csv(path, sep="\t", usecols=columns, chunksize=500_000) as batches:
            yield from validate_table(batches, columns)


def validate_table(batches, columns):
    last = 0
    for frame in batches:
        if not len(frame):
            continue
        if any(frame[k].dtype.kind not in "iu" for k in columns) or frame.isna().any().any():
            raise ValueError("Counts and coordinates must be non-null integers")
        c, pos, n, m, h = frame[columns].to_numpy(dtype="i8").T
        if (
            (c < 1)
            | (c > 22)
            | (pos < 0)
            | (pos >= BASE)
            | (m < 0)
            | (h < 0)
            | (n < 0)
            | (n > 2**31 - 1)
            | (m > n)
            | (h > n)
            | (m + h > n)
        ).any():
            raise ValueError("Invalid CpG counts or coordinates")
        key = c * BASE + pos
        if key[0] <= last or (np.diff(key) <= 0).any():
            raise ValueError("Sort by numeric chromosome and start, with one row per CpG")
        last = key[-1]
        yield key, n, m + h


def count_sample(path, domain, ref):
    """Aggregate two different confidence rules in one pass.

    The cell atlas uses the combined modification probability. Binding-region
    analysis only counts high-confidence individual states or canonical calls.
    Precalled tables supply one common denominator for both analyses.
    """
    path = Path(path)
    bam = path.suffix.lower() == ".bam"
    blood = domain == "blood"
    if not blood and not bam:
        raise ValueError("CNS coverage checks require a BAM with molecule identities")
    grid = ref["grid"]
    markers = ref["markers"]
    result = {}
    emb_n = np.zeros(len(ref["embedding"]), dtype="i8")
    emb_m = np.zeros_like(emb_n)
    if blood:
        # Keep per-CpG totals only at the small panel used by the NNLS comparator.
        n = np.zeros(len(markers), dtype="i8")
        m = np.zeros_like(n)
        depth = np.zeros(len(ref["tf_key"]), dtype="i8")
        modified = np.zeros_like(depth)
    else:
        reads = {k: [] for k in BRAINS}
        for k in reads:
            result[k] = np.zeros((2, len(ref[k + "_pos"])), dtype="i8")
    batch_names = None if blood else {}
    zhou_names = {}
    source = bam_calls(path, ref["lengths"], batch_names) if bam else table_calls(path)
    total = 0
    for block in source:
        coord = block[0]
        _, ok = matched(grid, coord)
        if not bam and not ok.all():
            raise ValueError(
                "Table contains a non-CpG GRCh38 position or incorrect coordinate system"
            )
        if bam:
            coord, a, b, ids = block[:, ok]
            summed = a + b
            # The combined modkit conversion rounds the two ML bytes together.
            hits = (summed >= 204).astype("i8")
            calls = hits + (summed <= 49)
        else:
            _, calls, hits = block
        total += int(calls.sum())
        ix, good = matched(ref["embedding"], coord)
        np.add.at(emb_n, ix[good], calls[good])
        np.add.at(emb_m, ix[good], hits[good])
        if not blood:
            for k in reads:
                idx, valid = matched(ref[k + "_sorted"], coord)
                use = valid & (calls > 0)

                loc = ref[k + "_order"][idx[use]]
                if k == "zhou":
                    zhou_names.update((i, batch_names[i]) for i in np.unique(ids[use]))
                reads[k].append((ids[use], loc, hits[use]))
                np.add.at(result[k][0], loc, 1)
                np.add.at(result[k][1], loc, hits[use])
            continue
        idx, valid = matched(markers, coord)
        # BAM extraction requires the complete dyad in the marker. Aggregate
        # tables assign each dyad to the tile containing its forward C.
        if bam:
            valid &= coord % 1000 != 999
        ix = idx[valid]
        np.add.at(n, ix, calls[valid])
        np.add.at(m, ix, hits[valid])
        if bam:
            hits = ((a >= 205) | (b >= 205)).astype("i8")
            calls = hits + (summed <= 50)
        tile = (coord // BASE) * STEP + (coord % BASE) // 1000
        pos, use = matched(ref["tf_sorted"], tile)
        ix = ref["tf_order"][pos[use]]
        np.add.at(depth, ix, calls[use])
        np.add.at(modified, ix, hits[use])
    if not total:
        raise ValueError("No confident GRCh38 CpG calls")
    if blood:
        # A covered CpG counts once for the NNLS beta, independent of its depth.
        sel = n > 0
        bins = ref["marker_bin"][sel]
        size = len(ref["marker_key"])
        result.update(
            sites=np.bincount(bins, minlength=size),
            calls=np.bincount(bins, n[sel], minlength=size),
            modified=np.bincount(bins, m[sel], minlength=size),
            beta_sum=np.bincount(bins, m[sel] / n[sel], minlength=size),
            tf_n=depth,
            tf_m=modified,
        )
    else:
        for k in reads:
            # Local molecule numbers preserve correlation in the bootstrap.
            # They cannot be traced to a read name or to the source BAM row.
            source_ids, loci, values = (np.concatenate(x) for x in zip(*reads[k]))
            if k == "zhou":
                # Reproduce the atlas evaluation's ordering for seeded resampling.
                # Names are discarded before serializing the count cache.
                names = sorted(set(zhou_names.values()))
                rank = {name: i for i, name in enumerate(names)}
                source_ids = np.fromiter((rank[zhou_names[i]] for i in source_ids), dtype="i8")
                order = np.lexsort((loci, source_ids))
                order = (
                    order[
                        np.r_[True, (np.diff(loci[order]) != 0) | (np.diff(source_ids[order]) != 0)]
                    ]
                    if len(order)
                    else order
                )
                source_ids, loci, values = source_ids[order], loci[order], values[order]
                result[k][0] = np.bincount(loci, minlength=result[k].shape[1])
                result[k][1] = np.bincount(loci, weights=values, minlength=result[k].shape[1])
            unique, local = np.unique(source_ids, return_inverse=True)
            result[k + "_reads"] = len(unique)
            result[k + "_events"] = np.asarray([local, loci, values], dtype="i8")
    covered = emb_n > 0
    e = ref["embedding_bin"][covered]
    size = len(ref["embedding_key"])
    means = np.bincount(e, weights=emb_m[covered] / emb_n[covered], minlength=size)
    count = np.bincount(e, minlength=size)
    result["embedding"] = np.divide(means, count, out=np.full(size, np.nan), where=count > 0)
    result["total"] = total
    return result


def index_reference(ref):
    """Prepare search indexes once for all libraries. Keep the fitted feature order."""
    grid = np.cumsum(ref.pop("cpg_delta"), dtype="i8")
    ref["grid"] = grid
    for name, key in [("tf", "tf_key"), ("tian", "tian_pos"), ("zhou", "zhou_pos")]:
        order = np.argsort(ref[key])
        ref[name + "_order"] = order
        ref[name + "_sorted"] = ref[key][order]
    keys = np.unique(np.concatenate([ref["blood_key"], *(ref[f"nn_key{i}"] for i in range(3))]))
    start = (keys.astype("i8") // STEP) * BASE + (keys % STEP) * 1000
    first = grid.searchsorted(start)
    width = grid.searchsorted(start + 1000) - first
    bins = np.repeat(np.arange(len(keys)), width)
    offsets = np.arange(len(bins)) + (first - np.cumsum(width) + width)[bins]
    ref.update(markers=grid[offsets], marker_key=keys, marker_bin=bins)
    order = np.argsort(ref["embedding_key"])
    keys = ref["embedding_key"][order].astype("i8")
    start = (keys // STEP) * BASE + (keys % STEP) * 1000
    first = grid.searchsorted(start)
    width = grid.searchsorted(start + 1000) - first
    bins = np.repeat(np.arange(len(keys)), width)
    offsets = np.arange(len(bins)) + (first - np.cumsum(width) + width)[bins]
    ref.update(embedding=grid[offsets], embedding_bin=order[bins])
    return ref
