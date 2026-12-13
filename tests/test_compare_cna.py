"""Synthetic controls and broad events for the secondary depth comparison."""

import csv
import gzip
import json
import tempfile
import unittest
from pathlib import Path

from oncotracer_cli import cli
from oncotracer_cli.compare_cna import BLOCKS, assess, compare, require_neighbors
from oncotracer_cli.runtime import OncoTracerError, runtime_root


def record(name, score, start=1, scale="arm"):
    return dict(
        sample=name, scale=scale, chrom="8", start=start, log2_raw=score, **dict.fromkeys(BLOCKS, score)
    )


class BroadComparisonTests(unittest.TestCase):
    def setUp(self):
        self.normals = [record(f"normal{i}", 0.0) for i in range(6)]

    def test_controls_are_held_out(self):
        row = assess(self.normals[0], self.normals)
        self.assertEqual(row["control_n"], 5)
        self.assertEqual(row["decision"], "rejected")
        self.assertEqual(assess(self.normals[0], self.normals[:5])["decision"], "insufficient")

    def test_region_specific_noise_and_missing_blocks(self):
        self.normals[0]["log2_raw"] = 0.42
        test = record("query", -0.36)
        self.assertEqual(assess(test, self.normals)["reason"], "below_threshold")
        test["qtr4"] = None
        self.assertEqual(assess(test, self.normals)["decision"], "insufficient")

    def test_direction_and_threshold(self):
        for sign, state in [(1, "gain"), (-1, "loss")]:
            sample = record("query", sign * 0.31)
            self.assertEqual(assess(sample, self.normals)["decision"], state)
            self.assertEqual(assess(dict(sample, even=0.0), self.normals)["decision"], "rejected")
            sample.update(qtr1=0.0, qtr2=0.0)
            self.assertEqual(assess(sample, self.normals)["reason"], "inconsistent_bins")

    def test_two_windows_must_touch_in_one_sample_and_chromosome(self):
        data = [record("x", -0.25, start, "window") for start in (1, 20_000_001, 60_000_001)]
        other = record("x", -0.25, 80_000_001, "window")
        data.extend(
            [dict(other, sample="y"), dict(other, chrom="9"), record("x", 0.4, 80_000_001, "window")]
        )
        rows = [assess(r, self.normals) for r in data]
        require_neighbors(rows)
        self.assertEqual([r["decision"] for r in rows], ["loss", "loss"] + ["rejected"] * 4)

    def fixture(self, folder):
        reference = runtime_root() / "bin/cna_codification/resources/hg38.cytoBand.txt.gz"
        names = ["query"] + [r["sample"] for r in self.normals]
        manifest = folder / "samples.tsv"
        manifest.write_text(
            "sample\trole\tcounts\nquery\ttumor\tbins.gz\n"
            + "".join(f"{s}\tnormal\tbins.gz\n" for s in names[1:])
        )
        with gzip.open(folder / "bins.gz", "wt") as handle:
            writer = csv.writer(handle, delimiter="\t")
            writer.writerow(
                [
                    "chromosome",
                    "start",
                    "end",
                    "gc",
                    "mappability",
                    "bases",
                    *["sample:" + name for name in names],
                ]
            )
            for c in range(1, 13):
                for i in range(100):
                    # Two successive low windows, one strong gain, and a neutral background.
                    query = 78 if c == 5 and 20 <= i < 60 else (150 if c == 8 else 100)
                    writer.writerow(
                        [
                            c,
                            i * 1_000_000 + 1,
                            (i + 1) * 1_000_000,
                            0.5,
                            1,
                            1,
                            query,
                            *[100 + (i == k) for k in range(6)],
                        ]
                    )
        return manifest, reference

    def test_grch38_cli_and_primary_preservation(self):
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d)
            manifest, _ = self.fixture(dest)
            primary = dest / "cna_events.tsv"
            primary.write_text("preserve\n")
            self.assertEqual(cli.main(["compare-cna", "--manifest", str(manifest), "--output", d]), 0)
            self.assertEqual(primary.read_text(), "preserve\n")
            with (dest / "relative_cna.tsv").open() as stream:
                calls = list(csv.DictReader(stream, delimiter="\t"))
            self.assertTrue(all(r["sample"] == "query" for r in calls))
            self.assertEqual(
                {r["region"] for r in calls if r["decision"] == "loss"},
                {"5:20000001-40000000", "5:40000001-60000000"},
            )
            self.assertIn("8p", {r["region"] for r in calls if r["decision"] == "gain"})
            self.assertEqual(json.loads((dest / "relative_cna.json").read_text())["retained_controls"], 0)

    def test_invalid_projects_fail_before_writing(self):
        with tempfile.TemporaryDirectory() as d:
            manifest, reference = self.fixture(Path(d))
            original = manifest.read_text()
            for invalid in [
                original.replace("query", "normal0"),
                original.replace("query", "missing"),
                original.replace("tumor", "unassigned"),
                original.replace("normal\t", "tumor\t"),
            ]:
                manifest.write_text(invalid)
                with self.assertRaises(OncoTracerError):
                    compare(manifest, reference)
