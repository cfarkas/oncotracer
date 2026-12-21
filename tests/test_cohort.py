"""Public contract tests use synthetic calls, independent of the reference download."""

import hashlib
from itertools import combinations, product
from pathlib import Path
from io import BytesIO
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from oncotracer_cli.cli import build_parser
from oncotracer_cli.cohort import counts, estimates, reference, statistics, workflow


class CohortFiles(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.tsv = self.root / "samples.tsv"
        for name in ("a", "b"):
            (self.root / (name + ".tsv")).write_text("chrom\tstart\tdepth\tm\th\n1\t0\t2\t1\t0\n")
        self.write("A", "B")

    def write(self, a, b):
        self.tsv.write_text(
            "sample\tparticipant\tstudy\tgroup\ttissue\tdomain\tpath\n"
            f"a\t{a}\tcohort\tX\tPB\tblood\ta.tsv\n"
            f"b\t{b}\tcohort\tY\tPB\tblood\tb.tsv\n"
        )

    def test_manifest(self):
        args = build_parser().parse_args(
            ["cohort", "--samples", str(self.tsv), "--dry-run", "--contrast", "X", "Y"]
        )
        with patch.object(reference, "resolve", side_effect=AssertionError):
            self.assertEqual(args.func(args), 0)
        self.write("same", "same")
        with self.assertRaisesRegex(ValueError, "one sample per participant"):
            workflow.manifest(args)
        self.write("a", "b")
        (self.root / "b.tsv").unlink()
        (self.root / "b.tsv").symlink_to("a.tsv")
        with self.assertRaisesRegex(ValueError, "same library"):
            workflow.manifest(args)

    def test_no_unverified_download_or_pickle(self):
        payload = b"model"
        with (
            patch.dict("os.environ", {"XDG_CACHE_HOME": str(self.root)}),
            patch.object(reference, "SHA256", hashlib.sha256(payload).hexdigest()),
            patch.object(reference, "SIZE", len(payload)),
            patch.object(
                reference, "urlopen", side_effect=[BytesIO(b"wrong"), BytesIO(payload)]
            ) as get,
        ):
            with self.assertRaisesRegex(ValueError, "checksum"):
                reference.resolve()
            path = reference.resolve()
            self.assertEqual(reference.resolve(), path)
            path.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "checksum"):
                reference.resolve()
            self.assertEqual(get.call_count, 2)

    def test_select_in_discovery_only(self):
        from oncotracer_cli.cohort.comparison import transfer

        data = pd.DataFrame(
            [
                dict(
                    sample=study + str(i),
                    study=study,
                    tissue=tissue,
                    group=g,
                    factor=f,
                    observed=i,
                    residual=i + 0.3,
                )
                for study in ["training", "replication"]
                for f in ["A", "B"]
                for i, (g, tissue) in enumerate([("X", "PB"), ("Y", "PB"), ("X", "Mixed")])
            ]
        )
        tests = pd.DataFrame(
            [
                dict(
                    study=st,
                    factor=f,
                    q=0.01 if (f == "A") == (st == "training") else 0.99,
                    contrast=kind,
                    estimate=0.6,
                    first="X",
                    second="Y",
                )
                for st in ["training", "replication"]
                for f in ["A", "B"]
                for kind in ["Observed", "Residual"]
            ]
        )
        with (
            patch("oncotracer_cli.cohort.comparison.heatmaps") as hm,
            patch("oncotracer_cli.cohort.comparison.violins") as vp,
        ):
            transfer(data, tests, "training", self.root)
        for draw in [hm, vp]:
            self.assertEqual(list(draw.call_args.args[1].index), ["A"])
        order = pd.read_table(self.root / "cross_study_columns.tsv")
        self.assertNotIn("training2", order["sample"].tolist())
        self.assertIn("replication2", order["sample"].tolist())

    def test_cpg_checks(self):
        path = self.root / "x.tsv"
        for bad in [
            "1\t0\t1\t1\t1",
            "1\t1\t3\t-1\t2",
            "0\t0\t4\t0\t0",
            "1\t0\t1.5\t1\t0",
            "1\t1\t2\t0\t0\n1\t1\t1\t1\t0",
        ]:
            path.write_text("chrom\tstart\tdepth\tm\th\n" + bad + "\n")
            with self.assertRaises(ValueError):
                list(counts.table_calls(path))
        table = pd.read_csv(self.root / "a.tsv", sep="\t")
        table.to_parquet(self.root / "a.parquet")
        for suffix in [".tsv", ".parquet"]:
            key, depth, mod = next(counts.table_calls(self.root / ("a" + suffix)))
            np.testing.assert_array_equal([key, depth, mod], [[counts.BASE], [2], [1]])
        loc, ok = counts.matched(np.array([1, 5]), np.array([0, 1, 3, 5, 9]))
        self.assertEqual(ok.tolist(), [False, True, False, True, False])
        self.assertEqual(loc[ok].tolist(), [0, 1])

    def test_bam_reverse_strand_and_missing_calls(self):
        import pysam
        import array

        path = self.root / "small.bam"
        header = {"HD": {"VN": "1.6", "SO": "coordinate"}, "SQ": [{"SN": "chr1", "LN": 100}]}

        def write(tags):
            with pysam.AlignmentFile(path, "wb", header=header) as f:
                for rev in (False, True):
                    r = pysam.AlignedSegment()
                    r.query_name = f"read{rev}"
                    r.flag = 16 if rev else 0
                    r.query_sequence = "ACGT"
                    r.query_qualities = [30] * 4
                    r.reference_id, r.reference_start, r.mapping_quality = 0, 2, 30
                    r.cigarstring = "4M"
                    if tags:
                        r.set_tag("MM", "C+mh?,0;")
                        r.set_tag("ML", array.array("B", [220, 12]))
                    f.write(r)

        write(True)
        coords, a, b, idx = next(counts.bam_calls(path, [100]))
        self.assertEqual(coords.tolist(), [counts.BASE + 3] * 2)
        self.assertEqual(a.tolist(), [220] * 2)
        self.assertEqual(b.tolist(), [12] * 2)
        with self.assertRaisesRegex(ValueError, "GRCh38"):
            list(counts.bam_calls(path, [101]))
        write(False)
        with self.assertRaisesRegex(ValueError, "5mC"):
            list(counts.bam_calls(path, [100]))

    def test_guide_exports_paired_modifications(self):
        import runpy

        docs = Path(__file__).resolve().parents[1] / "docs"
        script = docs / "assets/cell-types/cpg_counts.py"
        self.assertIn(hashlib.sha256(script.read_bytes()).hexdigest(), (docs / "cohort.md").read_text())
        export = runpy.run_path(str(script))["export"]
        output = self.root / "counts.parquet"
        grid = counts.BASE + np.array([7, 10, 18])
        # Both strands use the same forward C. Skip off-grid and uncertain calls.
        calls = np.array([
            counts.BASE + np.array([10, 7, 7, 7, 18, 19]),
            [205, 1, 20, 204, 40, 220],
            [2, 205, 30, 1, 11, 0],
            [0, 1, 2, 3, 4, 5],
        ])
        with (
            patch.object(reference, "resolve", return_value=None),
            patch.object(reference, "load", return_value={"grid": grid, "lengths": [100]}),
            patch.object(counts, "bam_calls", return_value=[calls]),
        ):
            self.assertEqual(export("reads.bam", output), 2)
            with self.assertRaises(FileExistsError):
                export("reads.bam", output)
        self.assertEqual(pd.read_parquet(output).values.tolist(), [[1, 7, 2, 0, 1], [1, 10, 1, 1, 0]])
        key, depth, modified = next(counts.table_calls(output))
        self.assertEqual(key.tolist(), grid[:2].tolist())
        self.assertEqual(depth.tolist(), [2, 1])
        self.assertEqual(modified.tolist(), [1, 1])

    def test_all_inadequate_coverage_plots(self):
        from oncotracer_cli.cohort.plots import fractions

        data = pd.DataFrame(
            [
                dict(
                    sample="s",
                    study="u",
                    group="g",
                    panel="Blood17",
                    cell_type=str(i),
                    lineage="B",
                    fraction=np.nan,
                    nnls=np.nan,
                )
                for i in range(17)
            ]
        )
        fractions(data, self.root)
        self.assertTrue((self.root / "Blood17_fractions_1.pdf").stat().st_size > 100)


class Statistics(unittest.TestCase):
    def test_overlap_weighted_permutation(self):
        groups = [np.array([0, 1, 2]), np.array([3, 4, 5, 6, 7])]
        labels = np.array([1, 0, 0, 1, 1, 1, 0, 0], bool)
        y = np.array([0, 2, 3, -2, 1, 0, 8, 8])[:, None] * [1.0, -2.0, 0.0]

        def delta(sets):
            v = np.zeros(len(labels))
            for choices, indices in zip(sets, groups):
                v[list(choices)] = 1
                v[indices] -= len(choices) / len(indices)
            return v @ y / (v @ v)

        ref = delta([[0], [3, 4, 5]])
        scores = np.array(
            [delta(s) for s in product(combinations(groups[0], 1), combinations(groups[1], 3))]
        )
        effect, p, kind, n = statistics.permutation_test(labels, groups, y)
        self.assertEqual((n, kind), (30, "exact"))
        np.testing.assert_allclose(effect, ref)
        np.testing.assert_allclose(p, (abs(scores) >= abs(ref) - 1e-9).mean(axis=0))

    def test_monte_carlo_finite_and_reproducible(self):
        label = np.arange(40) < 20
        result = [
            statistics.permutation_test(label, [np.arange(40)], np.arange(40)[:, None], 49, 35)
            for _ in range(2)
        ]
        self.assertEqual(result[0][2:], ("monte_carlo", 49))
        np.testing.assert_equal(result[0][1], result[1][1])
        self.assertGreaterEqual(result[0][1].min(), 1 / 50)

    def test_coverage_strata_multiple_testing(self):
        rows = []
        for i, (s, t, g) in enumerate(
            [
                ("A", "PB", "X"),
                ("A", "PB", "Y"),
                ("A", "Mixed", "X"),
                ("A", "Mixed", "Y"),
                ("B", "BM", "X"),
                ("B", "BM", "Y"),
                ("B", "PB", "X"),
            ]
        ):
            for f in ("f1", "f2", "f3"):
                rows.append(
                    dict(
                        sample=f"S{i}",
                        study=s,
                        tissue=t,
                        group=g,
                        factor=f,
                        site_bins=49 if i == 6 and f == "f3" else 50,
                        flank_bins=50,
                        observed=i,
                        residual=0.0,
                    )
                )
        out, coverage, notes = statistics.factor_tests(
            pd.DataFrame(rows), ["X", "Y"], 999, 41, True
        )
        self.assertFalse(notes)
        self.assertFalse(coverage.eligible["f3"])
        self.assertEqual(len(out), 12)
        self.assertTrue((out.family_size == 4).all())
        pooled = out.loc[out.study == "Pooled"]
        self.assertTrue((pooled.n_first == 2).all() and (pooled.assignments == 4).all())
        self.assertTrue((out.q >= out.p).all())
        self.assertTrue((out.loc[out.contrast == "Residual", "q"] == 1).all())

    def test_brain_and_read_resampling(self):
        n = np.ones(240, dtype=int)
        a = np.repeat(np.eye(2), 120, axis=0)
        sites = np.arange(len(n))
        z = {
            "p": np.stack([n, a[:, 0]]),
            "p_reads": 120,
            "p_events": np.stack([sites // 2, sites, a[:, 0].astype(int)]),
        }
        fit, qc = estimates.brain(z, {"p_ref": a}, "p")
        self.assertEqual(qc["rank"], 1)
        np.testing.assert_allclose(fit["fraction"], [1, 0])
        np.testing.assert_allclose(fit["lower90"], fit["upper90"])
        z["p_reads"] = 99
        self.assertIsNone(estimates.brain(z, {"p_ref": a}, "p")[0])

    def test_mixture_and_site_residual(self):
        af = estimates.bayesian(
            np.repeat(np.eye(2), 60, axis=0), np.ones(120), np.ones(120), np.tile([1.0, 0.0], 60)
        )
        np.testing.assert_allclose(af, [0.5, 0.5], atol=1e-6)
        r = {
            "factor": np.array(["f"]),
            "normal": np.array([[0.0, 1.0], [1.0, 0.0], [0.5, 0.5]]),
            "tf_key": np.arange(3),
            "tile_indices": np.arange(3),
            "tile_indptr": np.array([0, 2, 3]),
        }
        v = estimates.contrasts(
            {"tf_n": np.array([2.0, 0.0, 4.0]), "tf_m": np.array([2.0, 0.0, 2.0])},
            r,
            estimates.design(r),
            np.array([0.25, 0.75]),
        )
        self.assertEqual(v["observed"][0], 50)
        self.assertEqual(v["expected"][0], 25)
        self.assertEqual(v["residual"][0], 25)
