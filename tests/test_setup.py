"""First-use journeys: explicit commands must produce configurations run can read."""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from oncotracer_cli.cli import build_parser, main
from oncotracer_cli.engine import run_native
from oncotracer_cli.runtime import load_flat_yaml, render_flat_yaml
from oncotracer_cli.setup import _save_setup_files
from tests.test_native_methylation import Fixture


class SetupTests(unittest.TestCase):
    def setUp(self):
        # First use must ignore any Docker or Conda defaults saved by the developer.
        config = tempfile.TemporaryDirectory()
        self.addCleanup(config.cleanup)
        settings = patch.dict(os.environ, XDG_CONFIG_HOME=config.name)
        settings.start()
        self.addCleanup(settings.stop)
        # Dependency approval has its own terminal and browser integration tests.
        patcher = patch('oncotracer_cli.startup_dependencies.terminal_setup')
        patcher.start(); self.addCleanup(patcher.stop)

    def cli(self, *args):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            code = main(list(args))
        return code, output.getvalue()

    def test_setup_resave_backs_up_previous_files_and_preserves_other_contents(self):
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            files = {"run.yml":"threads: 1\n", "samplesheet.csv":"old sample\n", "sample_metadata.csv":"old metadata\n"}
            self.assertIsNone(_save_setup_files(project, files))
            result = project / "results/keep"; result.parent.mkdir(); result.write_bytes(b"existing result")
            backup = _save_setup_files(project, {**files, "run.yml":"threads: 2\n", "samplesheet.csv":"new sample\n"})
            self.assertEqual({p.name:p.read_text() for p in backup.iterdir()}, files)
            self.assertEqual((project / "config/run.yml").read_text(), "threads: 2\n")
            self.assertEqual(result.read_bytes(), b"existing result")
            self.assertIsNone(_save_setup_files(project, {"run.yml":"threads: 2\n"}))

    def test_setup_resave_rolls_back_if_publishing_the_yaml_fails(self):
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            original = {"run.yml":"old config\n", "samplesheet.csv":"old samples\n"}
            _save_setup_files(project, original)
            replace = os.replace
            def fail_yaml(source, destination):
                if Path(source).name == "run.yml":
                    raise OSError("fixture: cannot publish YAML")
                return replace(source, destination)
            with patch("oncotracer_cli.setup.os.replace", side_effect=fail_yaml), self.assertRaisesRegex(OSError, "cannot publish"):
                _save_setup_files(project, {"run.yml":"new config\n", "samplesheet.csv":"new samples\n"})
            for name, content in original.items():
                self.assertEqual((project / "config" / name).read_text(), content)
            self.assertEqual(next((project / "config/backups").glob("*/run.yml")).read_text(), original["run.yml"])

    def test_setup_resave_refuses_redirected_files_and_directories(self):
        from oncotracer_cli.runtime import OncoTracerError
        for name in ("config", "config/run.yml", "config/backups"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary); project = root / "project"; external = root / "external"
                if name.endswith("run.yml"):
                    external.write_text("keep me")
                else:
                    external.mkdir(); (external / "keep").write_text("keep me")
                target = project / name; target.parent.mkdir(parents=True, exist_ok=True)
                target.symlink_to(external)
                with self.assertRaises(OncoTracerError):
                    _save_setup_files(project, {"run.yml":"new settings\n"})
                self.assertEqual((external if external.is_file() else external / "keep").read_text(), "keep me")

    def test_active_run_prevents_setup_save_without_backup_or_staging(self):
        from oncotracer_cli.output_safety import claim_output_run
        from oncotracer_cli.runtime import OncoTracerError
        from tests.test_output_safety import IDENTITY, tree_snapshot
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary) / "project"
            _save_setup_files(project, {"run.yml": "mode: illumina\nthreads: 1\n"})
            config = project / "config/run.yml"
            # The guard follows the config even for a non-default output folder.
            with claim_output_run(Path(temporary) / "custom-results", config_path=config, identity=IDENTITY) as lease:
                before = tree_snapshot(project)
                with self.assertRaisesRegex(OncoTracerError, "configuration is in use"):
                    _save_setup_files(project, {"run.yml": "mode: illumina\nthreads: 2\n"})
                self.assertEqual(tree_snapshot(project), before)
                lease.validate()
            self.assertIsNotNone(_save_setup_files(project, {"run.yml": "mode: illumina\nthreads: 2\n"}))

    def test_run_cannot_start_during_setup_publication(self):
        import threading
        from oncotracer_cli.output_safety import claim_output_run
        from oncotracer_cli.runtime import OncoTracerError
        from tests.test_output_safety import IDENTITY
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary) / "project"
            _save_setup_files(project, {"run.yml": "mode: illumina\nthreads: 1\n"})
            entered, release = threading.Event(), threading.Event()
            errors = []
            replace = os.replace
            def delayed_replace(source, destination):
                if Path(source).name == "run.yml":
                    entered.set()
                    if not release.wait(5):
                        raise AssertionError("timed out holding setup publication")
                return replace(source, destination)
            def save():
                try:
                    _save_setup_files(project, {"run.yml": "mode: illumina\nthreads: 2\n"})
                except BaseException as error:
                    errors.append(error)
            with patch("oncotracer_cli.setup.os.replace", side_effect=delayed_replace):
                worker = threading.Thread(target=save)
                worker.start()
                try:
                    self.assertTrue(entered.wait(2))
                    with self.assertRaisesRegex(OncoTracerError, "configuration is in use"):
                        claim_output_run(project / "results", config_path=project / "config/run.yml", identity=IDENTITY)
                    self.assertFalse((project / "results").exists())
                finally:
                    release.set()
                    worker.join(3)
            self.assertFalse(worker.is_alive())
            self.assertEqual(errors, [])

    def test_explicit_named_ont_headless_setup_and_check(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fastq = root / "ONT/ONCO-001/fastq_pass/barcode01/batch.fastq"
            fastq.parent.mkdir(parents=True)
            fastq.write_text("@read\nACGT\n+\nIIII\n")
            project = root / "project"
            code, output = self.cli("setup", "--non-interactive", "--mode", "ont",
                "--project", str(project), "--reads-folder", str(root / "ONT"),
                "--ont-named-samples", "--barcodes", "ONCO-001", "--threads", "2")
            self.assertEqual(code, 0, output)
            saved = load_flat_yaml(project / "config/run.yml")
            self.assertTrue(saved["ont_named_samples"])
            self.assertEqual(saved["ont_sample_names"], "ONCO-001")
            code, output = self.cli("check", "--config", str(project / "config/run.yml"), "--json")
            self.assertEqual(code, 0, output)
            self.assertEqual(json.loads(output)["plan"]["samples"], ["ONCO-001"])
            self.assertFalse((project / "results").exists())
            self.assertFalse((project / "reference").exists())

    def test_single_illumina_library_with_spaces_hash_and_quotes_in_paths(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            reads = base / "reads #1's.fastq"
            reads.write_text("@read\nACGT\n+\nIIII\n")
            project = base / "study #1's files"
            code, output = self.cli(
                "setup",
                "--non-interactive",
                "--project",
                str(project),
                "--mode",
                "illumina",
                "--sample-name",
                "tumor1",
                "--fastq-1",
                str(reads),
                "--threads",
                "3",
            )
            self.assertEqual(code, 0, output)
            config = project / "config/run.yml"
            self.assertIn("validation runs automatically", output)
            self.assertIn("oncotracer run --backend conda --config", output)
            self.assertFalse((project / "results").exists())
            code, output = self.cli("check", "--config", str(config), "--json")
            self.assertEqual(code, 0, output)
            report = json.loads(output)
            self.assertEqual(report["plan"]["threads"], 3)
            self.assertEqual(report["plan"]["samples"], ["tumor1"])
            self.assertFalse((project / "reference").exists())
            saved = load_flat_yaml(config)
            self.assertEqual(saved["outdir"], str(project / "results"))
            self.assertFalse(saved["run_gistic"])
            self.assertFalse(saved["gistic_required"])
            original = config.read_bytes()
            code, _ = self.cli(
                "setup",
                "--non-interactive",
                "--project",
                str(project),
                "--mode",
                "illumina",
            )
            self.assertEqual(code, 2)
            self.assertEqual(config.read_bytes(), original)

    def test_ont_setup_requires_explicit_barcodes_and_keeps_sample_mapping(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Fixture(Path(temporary))
            project = fixture.root / "new-project"
            args = [
                "setup",
                "--non-interactive",
                "--project",
                str(project),
                "--mode",
                "ont",
                "--reads-folder",
                str(fixture.fastq.parent),
            ]
            code, output = self.cli(*args)
            self.assertEqual(code, 2, output)
            self.assertIn("Barcode folders", output)
            code, output = self.cli(
                *args, "--barcodes", "barcode01", "--sample-names", "sampleA"
            )
            self.assertEqual(code, 0, output)
            code, output = self.cli(
                "check", "--config", str(project / "config/run.yml"), "--json"
            )
            self.assertEqual(code, 0, output)
            self.assertEqual(json.loads(output)["plan"]["samples"], ["sampleA"])

    def test_methylation_setup_pins_local_assets_without_pod5_models(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Fixture(Path(temporary), "marlin")
            bam = fixture.root / "completed.bam"
            bam.write_bytes(b"fixture-bam")
            resources = fixture.root / "local-resources.yml"
            resources.write_text(render_flat_yaml(fixture.config()))
            project = fixture.root / "new-project"
            code, output = self.cli(
                "setup",
                "--non-interactive",
                "--project",
                str(project),
                "--mode",
                "ont",
                "--analysis",
                "methylation",
                "--reads-folder",
                str(fixture.fastq.parent),
                "--barcodes",
                "barcode01",
                "--classifier",
                "marlin",
                "--modbam",
                str(bam),
                "--resources",
                str(resources),
                "--cpu",
            )
            self.assertEqual(code, 0, output)
            config = load_flat_yaml(project / "config/run.yml")
            self.assertTrue(config["methylation_only"])
            self.assertFalse(config["methylation_gpu"])
            self.assertNotIn("methylation_dorado_model", config)
            self.assertNotIn("methylation_pod5_dir", config)
            self.assertEqual(len(config["marlin_model_sha256"]), 64)
            code, output = self.cli(
                "check", "--config", str(project / "config/run.yml"), "--json"
            )
            self.assertEqual(code, 0, output)
            plan = json.loads(output)["plan"]
            self.assertIn("modbam-cpu-alignment", plan["stages"])
            self.assertNotIn("ont-alignment", plan["stages"])
            self.assertIsNone(plan["caller"])

    def test_check_reports_multiple_missing_resources_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = root / "broken.yml"
            config.write_text(
                "mode: ont\nmethylation: true\nmethylation_classifier: marlin\n"
            )
            before = list(root.iterdir())
            code, output = self.cli("check", "--config", str(config), "--json")
            self.assertEqual(code, 2)
            report = json.loads(output)
            errors = "\n".join(report["errors"])
            for key in (
                "outdir",
                "marlin_model",
                "marlin_features",
                "marlin_probe_bed",
                "methylation_pod5_dir",
            ):
                self.assertIn(key, errors)
            self.assertEqual(before, list(root.iterdir()))

    def test_interactive_journey_uses_public_flags_and_same_config(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Fixture(Path(temporary))
            answers = iter(
                [
                    "ont",
                    "cna",
                    str(fixture.root / "study"),
                    str(fixture.fastq.parent),
                    "barcode01",
                    "sample1",
                ]
            )
            with patch("builtins.input", side_effect=lambda prompt: next(answers)), \
                 patch('oncotracer_cli.gpu_runtime.options', return_value={'detected': False}):
                code, output = self.cli("setup", "--manual")
            self.assertEqual(code, 0, output)
            self.assertTrue((fixture.root / "study/config/run.yml").is_file())

    def test_cpu_flag_overrides_yaml_gpu_and_device_flags_are_exclusive(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Fixture(Path(temporary))
            config = fixture.config()
            config["methylation_gpu"] = True
            config_path = fixture.root / "run.yml"
            config_path.write_text(render_flat_yaml(config))
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                run_native(config_path, root=ROOT, dry_run=True, methylation_gpu=False)
            self.assertEqual(
                json.loads(output.getvalue())["methylation"]["dorado_device"], "cpu"
            )
            args = build_parser().parse_args(
                ["run", "--config", str(config_path), "--cpu"]
            )
            self.assertFalse(args.gpu)
            with (
                contextlib.redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit),
            ):
                build_parser().parse_args(
                    ["run", "--config", str(config_path), "--cpu", "--gpu"]
                )

    def test_yaml_roundtrip_preserves_quoted_scalars_and_comments(self):
        values = {
            "a": "true",
            "b": "001",
            "c": "file # sample's data",
            "d": 'a "quoted" path',
            "e": "two\nlines",
        }
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "paths.yml"
            path.write_text(
                render_flat_yaml(values) + "other: '/work/it''s #1' # comment\n"
            )
            self.assertEqual(load_flat_yaml(path), {**values, "other": "/work/it's #1"})

    def test_conflicting_setup_flags_are_not_silently_ignored(self):
        cases = [
            (["--mode", "ont", "--samplesheet", "/data/samples.csv"], "does not apply"),
            (
                [
                    "--mode",
                    "illumina",
                    "--samplesheet",
                    "/data/samples.csv",
                    "--fastq-1",
                    "/data/reads.fastq",
                ],
                "choose --samplesheet",
            ),
            (
                ["--mode", "ont", "--analysis", "cna", "--classifier", "marlin"],
                "methylation flags need",
            ),
        ]
        for flags, expected in cases:
            with self.subTest(flags=flags):
                code, output = self.cli("setup", "--non-interactive", *flags)
                self.assertEqual(code, 2, output)
                self.assertIn(expected, output)
                self.assertNotIn("Traceback", output)

    @unittest.skipUnless(
        os.environ.get("ONCOTRACER_TEST_EXECUTABLE"), "installed launcher not selected"
    )
    def test_installed_setup_and_check_from_outside_checkout(self):
        for flag, automatic in (("--hg38_build", True), ("--build_reference", False)):
            with self.subTest(flag=flag):
                self._assert_installed_setup_reference_choice(flag, automatic)

    def _assert_installed_setup_reference_choice(self, flag, automatic):
        executable = str(Path(os.environ["ONCOTRACER_TEST_EXECUTABLE"]).resolve())
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            fastq = base / "reads #1's.fastq"
            fastq.write_text("@read1\nACGT\n+\nIIII\n")
            project = base / "study with spaces"
            environment = {
                key: value
                for key, value in os.environ.items()
                if key
                not in {"PYTHONPATH", "ONCOTRACER_ROOT", "ONCOTRACER_PAYLOAD_CACHE"}
            }
            setup = subprocess.run(
                [
                    executable,
                    "setup",
                    "--non-interactive",
                    "--project",
                    str(project),
                    flag,
                    "--mode",
                    "illumina",
                    "--sample-name",
                    "sample1",
                    "--fastq-1",
                    str(fastq),
                ],
                cwd=base,
                env=environment,
                capture_output=True,
                text=True,
            )
            self.assertEqual(setup.returncode, 0, setup.stdout + setup.stderr)
            check = subprocess.run(
                [
                    executable,
                    "check",
                    "--config",
                    str(project / "config/run.yml"),
                    "--json",
                ],
                cwd=base,
                env=environment,
                capture_output=True,
                text=True,
            )
            self.assertEqual(check.returncode, 0, check.stdout + check.stderr)
            self.assertEqual(json.loads(check.stdout)["plan"]["samples"], ["sample1"])
            self.assertEqual(
                load_flat_yaml(project / "config/run.yml")["lpwgs_root"],
                str(project / "reference"),
            )
            self.assertEqual(
                load_flat_yaml(project / "config/run.yml")["hg38_auto_download"],
                automatic,
            )
            self.assertFalse((project / "results").exists())
            self.assertFalse((project / "reference").exists())


if __name__ == "__main__":
    unittest.main()
