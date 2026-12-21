#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import re
import shlex
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
ACTIVE = [
    ROOT / "README.md",
    ROOT / "docs/index.md",
    ROOT / "docs/installation.md",
    ROOT / "docs/quick_start.md",
    ROOT / "docs/public_cohort.md",
    ROOT / "docs/post_ont_cpg.md",
    ROOT / "docs/auto_params.md",
    ROOT / "docs/running.md",
    ROOT / "docs/containers.md",
    ROOT / "docs/poetry.md",
    ROOT / "docs/configuration_v2.md",
    ROOT / "docs/gallery.md",
    ROOT / "docs/citation_research_use.md",
    ROOT / "docs/troubleshooting.md",
    ROOT / "docs/parity_release.md",
]


class NativeDocumentationTests(unittest.TestCase):
    def before_release_3_0(self, relative, content):
        for version in ("8.0.0", "7.0.0", "6.3.1", "6.3.0"):
            mixed_release = json.loads((ROOT / f"docs/assets/tutorial/release-{version}-compatibility.json").read_text())
            transition = mixed_release["files"].get(relative)
            if transition:
                self.assertEqual(transition["current_sha256"], hashlib.sha256(content).hexdigest())
                value = content.decode()
                for change in reversed(transition["changes"]):
                    self.assertEqual(value[change["start"]:change["end"]], change["current"])
                    value = value[:change["start"]] + change["recorded"] + value[change["end"]:]
                content = value.encode()
                self.assertEqual(transition["recorded_sha256"], hashlib.sha256(content).hexdigest())
        startup_release = json.loads((ROOT / "docs/assets/tutorial/release-6.2.0-compatibility.json").read_text())
        transition = startup_release["files"].get(relative)
        if transition:
            self.assertEqual(transition["current_sha256"], hashlib.sha256(content).hexdigest())
            value = content.decode()
            for change in reversed(transition["changes"]):
                self.assertEqual(value[change["start"]:change["end"]], change["current"])
                value = value[:change["start"]] + change["recorded"] + value[change["end"]:]
            content = value.encode()
            self.assertEqual(transition["recorded_sha256"], hashlib.sha256(content).hexdigest())
        patch_release = json.loads((ROOT / "docs/assets/tutorial/release-6.0.1-compatibility.json").read_text())
        transition = patch_release["files"].get(relative)
        if transition:
            self.assertEqual(transition["current_sha256"], hashlib.sha256(content).hexdigest())
            value = content.decode()
            for change in reversed(transition["changes"]):
                self.assertEqual(value[change["start"]:change["end"]], change["current"])
                value = value[:change["start"]] + change["recorded"] + value[change["end"]:]
            content = value.encode()
            self.assertEqual(transition["recorded_sha256"], hashlib.sha256(content).hexdigest())
        version6 = json.loads((ROOT / "docs/assets/tutorial/release-6.0-compatibility.json").read_text())
        transition = version6["files"].get(relative)
        if transition:
            self.assertEqual(transition["current_sha256"], hashlib.sha256(content).hexdigest())
            value = content.decode()
            for change in reversed(transition["changes"]):
                self.assertEqual(value[change["start"]:change["end"]], change["current"])
                value = value[:change["start"]] + change["recorded"] + value[change["end"]:]
            content = value.encode()
            self.assertEqual(transition["recorded_sha256"], hashlib.sha256(content).hexdigest())
        version5 = json.loads((ROOT / "docs/assets/tutorial/release-5.0-compatibility.json").read_text())
        transition = version5["files"].get(relative)
        if transition:
            self.assertEqual(transition["current_sha256"], hashlib.sha256(content).hexdigest())
            value = content.decode()
            for change in reversed(transition["changes"]):
                self.assertEqual(value[change["start"]:change["end"]], change["current"])
                value = value[:change["start"]] + change["recorded"] + value[change["end"]:]
            content = value.encode()
            self.assertEqual(transition["recorded_sha256"], hashlib.sha256(content).hexdigest())
        version41 = json.loads((ROOT / "docs/assets/tutorial/release-4.1-compatibility.json").read_text())
        transition = version41["files"].get(relative)
        if transition:
            self.assertEqual(transition["current_sha256"], hashlib.sha256(content).hexdigest())
            value = content.decode()
            for change in reversed(transition["changes"]):
                self.assertEqual(value[change["start"]:change["end"]], change["current"])
                value = value[:change["start"]] + change["recorded"] + value[change["end"]:]
            content = value.encode()
            self.assertEqual(transition["recorded_sha256"], hashlib.sha256(content).hexdigest())
        version4 = json.loads((ROOT / "docs/assets/tutorial/release-4.0-compatibility.json").read_text())
        transition = version4["files"].get(relative)
        if transition:
            self.assertEqual(transition["current_sha256"], hashlib.sha256(content).hexdigest())
            value = content.decode()
            for change in reversed(transition["changes"]):
                self.assertEqual(value[change["start"]:change["end"]], change["current"])
                value = value[:change["start"]] + change["recorded"] + value[change["end"]:]
            content = value.encode()
            self.assertEqual(transition["recorded_sha256"], hashlib.sha256(content).hexdigest())
        correction = json.loads((ROOT / "docs/assets/tutorial/native-cpg-rescue-compatibility.json").read_text())
        self.assertEqual(correction["schema"], 1)
        transition = correction["files"].get(relative)
        if transition:
            self.assertEqual(transition["current_sha256"], hashlib.sha256(content).hexdigest())
            value = content.decode()
            for change in reversed(transition["changes"]):
                self.assertEqual(value[change["start"]:change["end"]], change["current"])
                value = value[:change["start"]] + change["recorded"] + value[change["end"]:]
            content = value.encode()
            self.assertEqual(transition["recorded_sha256"], hashlib.sha256(content).hexdigest())
        record = json.loads((ROOT / "docs/assets/tutorial/release-3.0-compatibility.json").read_text())
        transition = record["files"].get(relative)
        if not transition:
            return content
        self.assertEqual(transition["current_sha256"], hashlib.sha256(content).hexdigest())
        value = content.decode()
        for change in reversed(transition["changes"]):
            self.assertEqual(value[change["start"]:change["end"]], change["current"])
            value = value[:change["start"]] + change["recorded"] + value[change["end"]:]
        content = value.encode()
        self.assertEqual(transition["recorded_sha256"], hashlib.sha256(content).hexdigest())
        return content

    def before_gpu_queue_options(self, relative, content):
        record = json.loads((ROOT / 'docs/assets/tutorial/gpu-queue-compatibility.json').read_text())
        self.assertEqual(record['schema'], 1)
        transition = record['files'].get(relative)
        if transition:
            self.assertEqual(transition['current_sha256'], hashlib.sha256(content).hexdigest())
            value = content.decode()
            for change in reversed(transition['changes']):
                self.assertEqual(value[change['start']:change['end']], change['current'])
                value = value[:change['start']] + change['recorded'] + value[change['end']:]
            content = value.encode()
            self.assertEqual(transition['recorded_sha256'], hashlib.sha256(content).hexdigest())
        return content

    def before_resume_controls(self, relative, content):
        compatibility = json.loads((ROOT / "docs/assets/tutorial/resume-sturgeon-compatibility.json").read_text())
        self.assertEqual(compatibility["schema"], 1)
        self.assertRegex(compatibility["base_commit"], r"^[0-9a-f]{40}$")
        transition = compatibility["files"].get(relative)
        if transition:
            self.assertEqual(transition["current_sha256"], hashlib.sha256(content).hexdigest())
            value = content.decode()
            for change in reversed(transition["changes"]):
                self.assertEqual(value[change["start"]:change["end"]], change["current"])
                value = value[:change["start"]] + change["recorded"] + value[change["end"]:]
            content = value.encode()
            self.assertEqual(transition["recorded_sha256"], hashlib.sha256(content).hexdigest())
        return content

    def captured_ont_source(self, relative: str, content: bytes) -> bytes:
        content = self.before_resume_controls(relative, content)
        compatibility = json.loads(
            (ROOT / "docs/assets/tutorial/named-ont-layout-compatibility.json").read_text()
        )
        self.assertEqual(compatibility["schema"], 1)
        self.assertRegex(compatibility["base_commit"], r"^[0-9a-f]{40}$")
        self.assertEqual(set(compatibility["files"]), {
            "oncotracer_cli/discovery.py", "oncotracer_cli/setup.py",
            "oncotracer_cli/wizard.py",
        })
        transition = compatibility["files"].get(relative)
        if transition:
            self.assertEqual(transition["current_sha256"], hashlib.sha256(content).hexdigest())
            self.assertTrue(transition["replacements"])
            for replacement in transition["replacements"]:
                current = replacement["current"].encode()
                recorded = replacement["recorded"].encode()
                self.assertTrue(current)
                self.assertNotEqual(current, recorded)
                self.assertEqual(content.count(current), 1)
                content = content.replace(current, recorded, 1)
            self.assertEqual(transition["recorded_sha256"], hashlib.sha256(content).hexdigest())
        return content

    def assert_recorded_source_matches(self, relative: str, expected: str) -> None:
        content = (ROOT / relative).read_bytes()
        if hashlib.sha256(content).hexdigest() == expected:
            return
        content = self.before_release_3_0(relative, content)
        if hashlib.sha256(content).hexdigest() == expected:
            return
        if relative == "oncotracer_cli/cli.py":
            content = self.before_release_3_0("CLI_BEFORE_RESUME", content)
        else:
            content = self.before_gpu_queue_options(relative, content)
        if hashlib.sha256(content).hexdigest() == expected:
            return
        from oncotracer_cli.cli import DEFAULT_IMAGE

        content = self.captured_ont_source(relative, content)
        continuation = json.loads(
            (ROOT / "docs/assets/tutorial/cpg-continuation-compatibility.json").read_text()
        )
        self.assertEqual(continuation["schema"], 1)
        self.assertEqual(set(continuation["files"]), {
            "oncotracer_cli/cli.py", "oncotracer_cli/setup.py",
        })
        transition = continuation["files"].get(relative)
        if transition:
            self.assertEqual(transition["current_sha256"], hashlib.sha256(content).hexdigest())
            self.assertTrue(transition["replacements"])
            for replacement in transition["replacements"]:
                current = replacement["current"].encode()
                recorded = replacement["recorded"].encode()
                self.assertTrue(current)
                self.assertNotEqual(current, recorded)
                self.assertEqual(content.count(current), 1)
                content = content.replace(current, recorded, 1)
            self.assertEqual(transition["recorded_sha256"], hashlib.sha256(content).hexdigest())
        if relative == "docs/assets/setup-demo/mock-api.js":
            cpg_review = json.loads(
                (ROOT / "docs/assets/tutorial/cpg-demo-compatibility.json").read_text()
            )
            self.assertEqual(cpg_review["schema"], 1)
            self.assertEqual(cpg_review["file"], relative)
            self.assertEqual(cpg_review["current_sha256"], hashlib.sha256(content).hexdigest())
            self.assertTrue(cpg_review["replacements"])
            for replacement in cpg_review["replacements"]:
                current = replacement["current"].encode()
                recorded = replacement["recorded"].encode()
                self.assertTrue(current)
                self.assertNotEqual(current, recorded)
                self.assertEqual(content.count(current), 1)
                content = content.replace(current, recorded, 1)
            self.assertEqual(cpg_review["recorded_sha256"], hashlib.sha256(content).hexdigest())
        compatibility = json.loads(
            (ROOT / "docs/assets/tutorial/image-default-compatibility.json").read_text()
        )
        self.assertEqual(compatibility["schema"], 1)
        self.assertEqual(set(compatibility["files"]), {
            "oncotracer_cli/cli.py", "docs/assets/setup-demo/mock-api.js",
        })
        # This receipt describes the earlier image change in the reconstructed
        # recording source. Later defaults are covered by the resume deltas.
        recorded_cli = self.before_resume_controls("oncotracer_cli/cli.py", self.before_release_3_0("CLI_BEFORE_RESUME", self.before_release_3_0("oncotracer_cli/cli.py", (ROOT / "oncotracer_cli/cli.py").read_bytes()))).decode()
        base_image = re.search(r'^DEFAULT_IMAGE = "([^"]+)"$', recorded_cli, re.M).group(1)
        self.assertEqual(compatibility["current_image"], base_image)
        transition = compatibility["files"].get(relative)
        if transition:
            self.assertEqual(transition["recorded_sha256"], expected)
            self.assertEqual(transition["current_sha256"], hashlib.sha256(content).hexdigest())
            current = compatibility["current_image"].encode()
            recorded = compatibility["recorded_image"].encode()
            self.assertNotEqual(current, recorded)
            self.assertEqual(content.count(current), 1)
            content = content.replace(current, recorded)
        self.assertEqual(hashlib.sha256(content).hexdigest(), expected, relative)

    def test_pip_installation_needs_no_checkout_and_source_route_uses_main(self) -> None:
        for relative in ("README.md", "docs/installation.md"):
            text = (ROOT / relative).read_text(encoding="utf-8")
            self.assertIn("pip install oncotracer", text)
            self.assertNotIn("git clone", text)
            self.assertNotIn("improve/beginner-setup-methylation", text)
            self.assertNotIn("not in the v2.0.0 release executable", text)
        advanced = (ROOT / "docs/developer_guide.md").read_text(encoding="utf-8")
        self.assertIn("git clone --branch main https://github.com/cfarkas/oncotracer.git oncotracer-src", advanced)
        self.assertIn("pip install -e ./oncotracer-src", advanced)

    def test_pages_validates_prs_and_deploys_only_main_artifacts(self) -> None:
        text = (ROOT / ".github/workflows/docs.yml").read_text(encoding="utf-8")
        workflow = yaml.load(text, Loader=yaml.BaseLoader)
        self.assertEqual(workflow["permissions"], {"contents": "read"})
        self.assertIn("pull_request", workflow["on"])
        self.assertEqual(workflow["on"]["push"]["branches"], ["main"])
        self.assertEqual(workflow["concurrency"]["cancel-in-progress"], "false")
        self.assertIn("github.event.pull_request.number", workflow["concurrency"]["group"])

        build = workflow["jobs"]["build"]
        deploy = workflow["jobs"]["deploy"]
        trusted_main = "github.ref == 'refs/heads/main' && github.event_name != 'pull_request'"
        self.assertEqual(deploy["if"], trusted_main)
        self.assertEqual(deploy["needs"], "build")
        self.assertEqual(deploy["permissions"], {"pages": "write", "id-token": "write"})
        self.assertEqual(deploy["environment"]["name"], "github-pages")
        self.assertNotIn("permissions", build)
        self.assertNotIn("contents: write", text)
        self.assertNotIn("gh-deploy", text)
        self.assertNotIn("pull_request_target", text)
        self.assertIn("python3 tests/test_docs_style.py", text)
        self.assertIn("python3 -m unittest tests.test_native_docs -q", text)
        self.assertIn("mkdocs build --strict --site-dir site", text)
        self.assertIn('Path("site/build-info.json")', text)
        self.assertIn('"source_commit": os.environ["GITHUB_SHA"]', text)
        self.assertEqual(build["steps"][0]["with"]["persist-credentials"], "false")
        for action in ("actions/configure-pages@45bfe0192ca1faeb007ade9deae92b16b8254a0d", "actions/upload-pages-artifact@fc324d3547104276b827a68afc52ff2a11cc49c9"):
            step = next(step for step in build["steps"] if step.get("uses") == action)
            self.assertEqual(step["if"], trusted_main)
        self.assertEqual(deploy["steps"][0]["uses"], "actions/deploy-pages@368f82528645a54fb793d4d04e342629a3f51346")

    def test_beginner_guides_stay_short_and_use_public_commands(self) -> None:
        budgets = {
            "README.md": 800,
            "docs/setup.md": 950,
            "docs/installation.md": 650,
            "docs/quick_start.md": 1000,
            "docs/public_cohort.md": 850,
            "docs/quickstart_terminal.md": 1200,
            "docs/configuration/methylation.md": 1100,
            "docs/auto_params.md": 900,
            "docs/full_tutorial.md": 1200,
            "docs/six_tumor_four_normal.md": 650,
            "docs/configuration/pathology.md": 750,
        }
        for relative, words in budgets.items():
            with self.subTest(page=relative):
                text = (ROOT / relative).read_text(encoding="utf-8")
                self.assertLess(len(text.split()), words)
                self.assertNotRegex(text, r"run_QS\d+\.sh")
                if relative not in {"README.md", "docs/installation.md", "docs/quick_start.md", "docs/public_cohort.md"}:
                    self.assertIn("--config", text)
                self.assertIn("--backend", text)

    def test_primary_docs_use_global_binary(self) -> None:
        for path in ACTIVE:
            text = path.read_text(encoding="utf-8")
            self.assertIn("oncotracer", text.lower(), path)
            self.assertNotIn("carlosfarkas/oncotracer:latest", text)

    def test_current_gateway_is_supported_and_retired_scripts_are_rejected(self) -> None:
        from tests.test_examples_start_from_clone import retired_public_entrypoints
        supported = (
            "oncotracer --interactive --backend conda",
            "nextflow run /absolute/path/to/oncotracer-src/main.nf --interactive --backend conda",
            "nextflow run cfarkas/oncotracer -r main --interactive",
        )
        for relative in ("README.md", "docs/index.md", "docs/setup.md", "docs/nextflow_entry.md"):
            for command in supported:
                with self.subTest(page=relative, command=command):
                    self.assertEqual(retired_public_entrypoints(relative, command), [])
                    for launcher in ("run_QS1.sh", "run_QS2.sh", "run_example.sh"):
                        self.assertEqual(retired_public_entrypoints(relative, command + " " + launcher), [launcher])

    def test_quickstart_recordings_match_current_ui_and_linked_media(self) -> None:
        from oncotracer_cli.web_ui import PAGE
        assets = ROOT / "docs/assets/tutorial"
        record = json.loads((assets / "quick-start-recording.json").read_text(encoding="utf-8"))
        self.assertIs(record["passed"], True)
        self.assertIs(record["analysis_started"], False)
        self.assertIs(record["real_reads_downloaded"], False)
        self.assertEqual(record["ui_page_sha256"], hashlib.sha256(self.before_release_3_0("PAGE", PAGE.encode())).hexdigest())
        self.assertEqual(record["mock_api_sha256"], hashlib.sha256(
            self.before_release_3_0("docs/assets/setup-demo/mock-api.js", (ROOT / "docs/assets/setup-demo/mock-api.js").read_bytes())).hexdigest())
        for relative, expected in record["source_files"].items():
            self.assertEqual(expected, hashlib.sha256(self.before_release_3_0(relative, (ROOT / relative).read_bytes())).hexdigest(), relative)
        pages = {"quick-start-illumina-ont": None,
                 "quick-start-illumina": "docs/quick_start.md",
                 "quick-start-ont": "docs/quick_start.md",
                 "quick-start-hcc1143": "docs/public_cohort.md",
                 "continue-analysis": "docs/running.md"}
        self.assertEqual({video["name"] for video in record["videos"]}, set(pages))
        self.assertEqual(len(record["videos"]), len(pages))
        for video in record["videos"]:
            with self.subTest(video=video["name"]):
                self.assert_recording_media(video, pages[video["name"]])
                self.assertNotIn("/api/run", json.dumps(video.get("scenes", [])))
                self.assertIn("Continue an existing analysis", json.dumps(video["cues"]))
                if video["name"] == "continue-analysis":
                    self.assertIn("/api/resume", json.dumps(video["scenes"]))
                    self.assertIn("Incomplete alignments", json.dumps(video["cues"]))
                else:
                    self.assertIn("Choose New analysis", json.dumps(video["cues"]))

    def test_post_ont_cpg_recording_keeps_explicit_groups_and_stops_after_save(self) -> None:
        from oncotracer_cli.web_ui import PAGE

        assets = ROOT / "docs/assets/tutorial"
        record = json.loads((assets / "post-ont-cpg-recording.json").read_text())
        self.assertEqual(record["schema"], 1)
        for key in ("passed", "synthetic_inputs", "named_sample_layout",
                    "source_signal_was_unset", "explicit_classifier_assignments",
                    "unknown_sample_unassigned", "clinical_roles_unchanged",
                    "original_fixture_files_unchanged", "restored_previous_project",
                    "source_project_unchanged"):
            self.assertIs(record[key], True, key)
        for key in ("analysis_started", "real_reads_downloaded", "patient_data"):
            self.assertIs(record[key], False, key)
        self.assertEqual(record["forbidden_actions"], [])
        self.assertEqual(record["page_errors"], [])
        self.assertIn("real loopback WebServer", record["api"])
        self.assertEqual(record["entrypoint"],
                         "oncotracer --interactive --cpg-from /path/to/ONT-project")
        self.assertEqual(record["ui_page_sha256"], hashlib.sha256(self.before_release_3_0("PAGE", PAGE.encode())).hexdigest())
        self.assertTrue({"oncotracer_cli/web.py", "oncotracer_cli/web_ui.py",
                         "oncotracer_cli/setup.py", "oncotracer_cli/cpg_setup.py",
                         "scripts/record_post_ont_cpg_video.py"
                         }.issubset(record["source_files"]))
        self.assertEqual(record["sample_names"], ["ONCO-001", "ONCO-002", "ONCO-003"])
        self.assertEqual(record["unknown_sample"], "ONCO-003")
        self.assertEqual(record["auto_selected_signal"], "pod5")
        self.assertIn("not scientifically valid", record["resource_validation_scope"])
        for relative, expected in record["source_files"].items():
            self.assertFalse(Path(relative).is_absolute())
            self.assertNotIn("..", Path(relative).parts)
            content = self.before_release_3_0(relative, (ROOT / relative).read_bytes())
            self.assertEqual(hashlib.sha256(content).hexdigest(), expected, relative)
        self.assertEqual([(row["sample_id"], row["classifier"]) for row in record["pointer_drags"]],
                         [(0, "marlin"), (1, "sturgeon"), (2, "marlin"), (2, "")])
        self.assertTrue(all(row["pointer_events"] is True for row in record["pointer_drags"]))
        self.assertEqual(len(record["saved_groups"]), 2)
        self.assertEqual(len(record["prepare_requests"]), 2)
        projects = set()
        assignments = [{"id": 0, "classifier": "marlin"},
                       {"id": 1, "classifier": "sturgeon"}, {"id": 2, "classifier": ""}]
        for group, request, classifier, sample in zip(
            record["saved_groups"], record["prepare_requests"],
            ("marlin", "sturgeon"), ("ONCO-001", "ONCO-002")
        ):
            self.assertEqual((group["classifier"], group["sample"], group["included"], group["excluded"]),
                             (classifier, sample, 1, 2))
            self.assertEqual(group["unknown_sample_excluded"], "ONCO-003")
            for key in ("configuration_saved", "configuration_checked"):
                self.assertIs(group[key], True, key)
            for key in ("analysis_started", "results_created", "reference_created"):
                self.assertIs(group[key], False, key)
            self.assertRegex(group["config_sha256"], r"^[0-9a-f]{64}$")
            self.assertEqual(group["signal_source"], "pod5")
            self.assertEqual(group["selected_signal_files"],
                             [f"ONT/{sample}/pod5_pass/barcode01/synthetic.pod5"])
            self.assertEqual(request["methylation_source"], "pod5")
            self.assertEqual(Path(request["methylation_path"]).name, "ONT")
            self.assertEqual(request["analysis"], "methylation")
            self.assertEqual(request["classifier"], classifier)
            self.assertEqual(request["accept_sturgeon_license"], classifier == "sturgeon")
            self.assertIs(request["variants"], False)
            self.assertEqual(request["methylation_assignments"], assignments)
            self.assertEqual([row["name"] for row in request["samples"]],
                             ["ONCO-001", "ONCO-002", "ONCO-003"])
            self.assertEqual([(row["type"], row["role"]) for row in request["samples"]],
                             [("cancer", "tumor")] * 3)
            self.assertIs(group["separate_project"], True)
            projects.add(request["project"])
        self.assertEqual(len(projects), 2)
        self.assertEqual(len(record["videos"]), 1)
        video = record["videos"][0]
        self.assertEqual(video["name"], "post-ont-cpg")
        self.assertGreaterEqual(video["duration_seconds"], 30)
        self.assertLessEqual(video["duration_seconds"], 60)
        self.assertEqual((video["codec"], video["pixel_format"]), ("h264", "yuv420p"))
        self.assertIs(video["faststart"], True)
        self.assert_recording_media(video, "docs/post_ont_cpg.md")
        self.assertIn("post_ont_cpg.md", (ROOT / "mkdocs.yml").read_text())
        last_end = 0.0
        for cue in video["cues"]:
            self.assertGreaterEqual(cue["start"], last_end)
            self.assertGreater(cue["end"], cue["start"])
            self.assertLessEqual(cue["end"], video["duration_seconds"])
            self.assertTrue(cue["title"] and cue["text"])
            last_end = cue["end"]

    def assert_recording_media(self, video, relative, *, extra_extensions=()) -> None:
        assets = ROOT / "docs/assets/tutorial"
        page = (ROOT / relative).read_text(encoding="utf-8") if relative else None
        self.assertGreater(video["duration_seconds"], 0)
        self.assertEqual(set(video["files"]), {".mp4", ".jpg", ".vtt", ".txt", *extra_extensions})
        for extension, item in video["files"].items():
            self.assertEqual(item["name"], video["name"] + extension)
            content = (assets / item["name"]).read_bytes()
            self.assertGreater(len(content), 0)
            self.assertEqual(len(content), item["bytes"])
            self.assertEqual(hashlib.sha256(content).hexdigest(), item["sha256"])
            if page is not None and extension in {".mp4", ".jpg", ".vtt", ".txt"}:
                self.assertIn(item["name"], page)
        captions = (assets / (video["name"] + ".vtt")).read_text(encoding="utf-8")
        self.assertTrue(captions.startswith("WEBVTT"))
        self.assertIn("-->", captions)
        self.assertTrue((assets / (video["name"] + ".txt")).read_text(encoding="utf-8").strip())

    def test_terminal_recordings_match_source_and_saved_only_sessions(self) -> None:
        assets = ROOT / "docs/assets/tutorial"
        record = json.loads((assets / "quick-start-terminal-recording.json").read_text(encoding="utf-8"))
        self.assertEqual(record["schema"], 1)
        self.assertIs(record["passed"], True)
        self.assertIs(record["analysis_started"], False)
        self.assertIs(record["synthetic_inputs"], True)
        self.assertIs(record["real_reads_downloaded"], False)
        self.assertTrue({"oncotracer_cli/wizard.py", "oncotracer_cli/setup.py",
                         "oncotracer_cli/cli.py", "oncotracer_cli/discovery.py",
                         "scripts/record_terminal_quickstarts.py"}.issubset(record["source_files"]))
        for relative, expected in record["source_files"].items():
            self.assertFalse(Path(relative).is_absolute())
            self.assertNotIn("..", Path(relative).parts)
            self.assert_recorded_source_matches(relative, expected)
        pages = {"quick-start-terminal-illumina": "docs/quick_start.md",
                 "quick-start-terminal-ont": "docs/quick_start.md",
                 "quick-start-terminal-hcc1143": "docs/public_cohort.md"}
        self.assertEqual({video["name"] for video in record["videos"]}, set(pages))
        self.assertEqual(len(record["videos"]), len(pages))
        for video in record["videos"]:
            with self.subTest(video=video["name"]):
                self.assert_recording_media(video, pages[video["name"]], extra_extensions=(".cast",))
                self.assertEqual(video["exit_code"], 0)
                command = shlex.split(video["command"]) if isinstance(video["command"], str) else video["command"]
                self.assertIn("setup", command)
                self.assertIn("--terminal", command)
                self.assertNotIn("--run", command)
                self.assertTrue(video["answers"][-1]["prompt"].startswith("Final action"))
                self.assertEqual(video["answers"][-1]["answer"], "save")
                checks = video["config_checks"]
                self.assertIs(checks["saved"], True)
                for key in ("analysis_started", "reference_created", "results_created"):
                    self.assertIs(checks[key], False, key)
                expected_mode, expected_caller, expected_bins = (
                    ("ont", "ichorcna", 500) if video["name"].endswith("-ont")
                    else ("illumina", "qdnaseq", 100)
                )
                self.assertEqual((checks["mode"], checks["caller"], checks["bin_size_kb"]),
                                 (expected_mode, expected_caller, expected_bins))
                self.assertEqual(checks["threads"], 4)
                self.assertIs(checks["run_variants"], False)
                self.assertIs(checks["hg38_auto_download"], True)
                expected_samples = {
                    "quick-start-terminal-illumina": ["ERR12341627"],
                    "quick-start-terminal-ont": ["DRR165691"],
                    "quick-start-terminal-hcc1143": ["HCC1143_BEZ235", "HCC1143_DMSO", "HCC1143_TRAMETINIB"],
                }[video["name"]]
                self.assertEqual(checks["samples"], expected_samples)
                self.assertEqual([item["sample"] for item in checks["metadata"]], expected_samples)
                for item in checks["metadata"]:
                    self.assertEqual((item["sample_type"], item["analysis_role"]), ("cancer", "tumor"))
                    sample = item["sample"]
                    expected_files = (["DRR165691_1.fastq.gz"] if expected_mode == "ont" else
                                      [f"{sample}_{mate}.fastq.gz" for mate in
                                       (("R1", "R2") if sample.startswith("HCC1143_") else ("1", "2"))])
                    self.assertEqual(sorted(Path(file).name for file in json.loads(item["fastq_files"])), expected_files)
                cast = [json.loads(line) for line in (assets / (video["name"] + ".cast")).read_text(encoding="utf-8").splitlines()]
                self.assertEqual(cast[0]["version"], 2)
                output = "".join(event[2] for event in cast[1:] if event[1] == "o")
                self.assertIn("Final action", output)
                self.assertIn("Saved without starting analysis", output)

    def test_architecture_overview_keeps_implementation_details_separate(self) -> None:
        text = (ROOT / "docs/native_architecture.md").read_text(encoding="utf-8")
        self.assertLess(len(text.split()), 400)
        for required in (
            "# How OncoTracer works",
            "## What happens to your data?",
            "## What is optional?",
            "## Can I restart a run?",
            "## How do I check what ran?",
            "running.md#resume-behavior",
            "installation.md",
            "outputs.md",
        ):
            self.assertIn(required, text)
        for technical_detail in (
            "authenticated rollback journal",
            "canonical prefix",
            "SHA-256",
            "zipapp",
            "SIGKILL",
        ):
            self.assertNotIn(technical_detail, text)

        # Keep existing bookmarks usable while headings become reader-friendly.
        for anchor in (
            "native-architecture",
            "stage-graph",
            "single-file-executable",
            "installer-ownership-boundary",
            "native-invariant",
        ):
            self.assertIn(f'<a id="{anchor}"></a>', text)

        nav = yaml.safe_load((ROOT / "mkdocs.yml").read_text(encoding="utf-8"))["nav"]
        reference = next(item["Reference"] for item in nav if "Reference" in item)
        analyses = next(item["Analyses"] for item in reference if "Analyses" in item)
        self.assertIn({"How OncoTracer works": "native_architecture.md"}, analyses)
        advanced = (ROOT / "docs/architecture_details.md").read_text(encoding="utf-8")
        self.assertIn("native_architecture.md", advanced)

    def test_readme_is_a_landing_page(self) -> None:
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        # Separate fenced terminal examples need more lines without more prose.
        # The independent 800-word landing-page limit remains unchanged.
        self.assertLess(len(text.splitlines()), 150)
        self.assertIn("docs/installation.md", text)
        headings = re.findall(r"^## (.+)$", text, re.MULTILINE)
        self.assertTrue(headings)
        self.assertEqual(headings[0].casefold(), "quick start")
        self.assertIn("oncotracer --interactive --backend conda", text)
        self.assertNotIn("not in the v2.0.0 release executable", text)
        self.assertIn("complete documentation", text.lower())

    def test_all_markdown_fences_are_balanced(self) -> None:
        for path in [ROOT / "README.md", *ROOT.glob("docs/*.md")]:
            text = path.read_text(encoding="utf-8")
            self.assertEqual(text.count("```") % 2, 0, path)

    def test_optional_classifier_is_documented_as_native(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8").lower()
        configuration = (
            (ROOT / "docs/configuration_v2.md").read_text(encoding="utf-8").lower()
        )
        architecture = (
            (ROOT / "docs/native_architecture.md").read_text(encoding="utf-8").lower()
        )
        self.assertIn("run_cna_classifier: true", readme)
        self.assertIn("run_cna_classifier: true", configuration)
        self.assertIn("optional cna classifier", architecture)
        self.assertNotIn("nextflow run", configuration)

    def test_parity_documentation_matches_the_executable_gate(self) -> None:
        text = (ROOT / "docs/parity_release.md").read_text(encoding="utf-8")
        self.assertIn("state-specific CNA genomic-coverage recall and precision", text)
        self.assertIn("corrected input log₂-signal Pearson correlation", text)
        self.assertIn("complete ten-process set", text)
        self.assertIn("exact Nextflow work directory", text)
        self.assertIn("An incomplete resume fragment", text)
        self.assertNotIn("four-process final-resume", text)
        self.assertNotIn("event recall and precision of at least", text)
        self.assertNotIn("refined-bin Pearson correlation", text)

    def test_user_manual_publishes_benchmarks_and_excludes_internal_records(self) -> None:
        config = yaml.safe_load((ROOT / "mkdocs.yml").read_text())
        self.assertIn({"Model benchmarks": [
            {"Cell fractions and confusion matrices": "benchmarks/models/index.md"},
            {"Clinical-group predictions": "benchmarks/models/clinical.md"},
        ]}, config["nav"])

        excluded = set(config["exclude_docs"].splitlines())
        nav = yaml.safe_dump(config["nav"])
        for page in ("architecture_details.md", "developer_guide.md", "parity_release.md",
                     "poetry.md", "repository_guide.md"):
            with self.subTest(page=page):
                self.assertTrue((ROOT / "docs" / page).is_file())
                self.assertIn("/" + page, excluded)
                self.assertNotIn(page, nav)
        self.assertIn("/releases/", excluded)
        self.assertIn("/benchmarks/2026-*.md", excluded)
        landing = (ROOT / "docs/index.md").read_text()
        self.assertIn("(benchmarks/models/index.md)", landing)
        self.assertIn("(benchmarks/models/clinical.md)", landing)

    def test_standalone_payload_cache_contract_is_documented(self) -> None:
        architecture = (ROOT / "docs/architecture_details.md").read_text(
            encoding="utf-8"
        )
        installation = (ROOT / "docs/installation_details.md").read_text(encoding="utf-8")
        troubleshooting = (ROOT / "docs/troubleshooting.md").read_text(encoding="utf-8")

        cache_layout = "$XDG_CACHE_HOME/oncotracer/<version>/<executable-sha256>/payload"
        self.assertIn(cache_layout, architecture)
        self.assertIn(cache_layout, installation)
        for required in (
            "canonical path",
            "normalized mode",
            "size",
            "SHA-256",
            "Symlinks",
            "special files",
        ):
            self.assertIn(required, architecture)
        self.assertIn("process-scoped temporary payload", architecture)
        self.assertIn("does not populate the persistent cache", installation)
        self.assertIn("unset ONCOTRACER_PAYLOAD_CACHE", troubleshooting)
        self.assertIn(
            "preserves them rather than recursively deleting", troubleshooting
        )
        self.assertIn("success, error, or interruption", troubleshooting)

    def test_installer_ownership_and_atomic_replacement_are_documented(self) -> None:
        installation = (ROOT / "docs/installation_details.md").read_text(encoding="utf-8")
        architecture = (ROOT / "docs/architecture_details.md").read_text(
            encoding="utf-8"
        )
        parameters = (ROOT / "docs/configuration/parameter_reference.md").read_text(
            encoding="utf-8"
        )
        troubleshooting = (ROOT / "docs/troubleshooting.md").read_text(encoding="utf-8")
        poetry = (ROOT / "docs/poetry.md").read_text(encoding="utf-8")

        for required in (
            "never adopts a populated Conda directory",
            "ownership-checked lock",
            "Unrelated siblings",
            "same-directory transaction",
            "container provenance",
            "Existing unowned files",
        ):
            self.assertIn(required, installation)
        for required in (
            "authenticated rollback journal",
            "fixed isolated `poetry-runtime` child",
            "created directly at its final canonical prefix",
            "exact file inventory",
            "checkout-local virtual",
            "Neither `--force` path adopts or pre-deletes",
        ):
            self.assertIn(required, architecture)
        self.assertIn("Backend-irrelevant options are errors", parameters)
        self.assertIn("cannot adopt or erase an unowned", troubleshooting)
        self.assertIn("does not alter Poetry's global environment", poetry)
        self.assertIn("poetry-runtime/bin/oncotracer", poetry)
        self.assertNotIn("poetry run oncotracer", poetry)

    def test_native_ci_uses_exact_semantic_tool_probes(self) -> None:
        workflow = (ROOT / ".github/workflows/native-v2-ci.yml").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("bash -lc", workflow)
        self.assertNotRegex(
            workflow,
            r"command -v\s+(?:bwa|picard|readCounter|gistic2|Rscript)",
        )
        self.assertNotRegex(
            workflow,
            r"(?m)(?:bwa|picard|readCounter|gistic2).*2>&1\s*\|\|\s*true\s*$",
        )

        for status_check in (
            'test "$BWA_STATUS" -eq 1',
            'test "$PICARD_STATUS" -eq 1',
            'test "$READCOUNTER_STATUS" -eq 255',
            'test "$GISTIC_STATUS" -eq 0',
        ):
            self.assertGreaterEqual(workflow.count(status_check), 2, status_check)
        for semantic_output in (
            "Program: bwa",
            "USAGE: PicardCommandLine",
            "Please specify a BAM file.",
            "Usage: gp_gistic2_from_seg",
        ):
            self.assertGreaterEqual(workflow.count(semantic_output), 2, semantic_output)

        self.assertGreaterEqual(workflow.count('test "${#MCR_ROOTS[@]}" -eq 1'), 2)
        self.assertGreaterEqual(
            workflow.count("env -u LD_LIBRARY_PATH -u LD_LIBRARY_PATH_MCR"), 2
        )
        self.assertGreaterEqual(workflow.count("CUDA_VISIBLE_DEVICES="), 2)
        self.assertGreaterEqual(workflow.count("NVIDIA_VISIBLE_DEVICES=void"), 2)

    def test_server_validation_driver_is_safe_and_auditable(self) -> None:
        driver = ROOT / "scripts/validate_v2_release.sh"
        text = driver.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("#!/usr/bin/env bash\n"))
        for option in (
            "--validation-root",
            "--threads",
            "--resume",
            "--shared-reference",
        ):
            self.assertIn(option, text)
        self.assertIn('[[ -n "$VALIDATION_ROOT_ARG" ]] || die', text)
        self.assertIn('[[ "$VALIDATION_ROOT" != "/" ]] || die', text)
        self.assertIn('case "$VALIDATION_ROOT/" in', text)
        self.assertIn('"$REPOSITORY_ROOT/"*)', text)
        self.assertIn(".oncotracer-v2-release-validation-root", text)

        self.assertNotIn("rm -rf", text)
        self.assertNotIn("nvidia-smi", text.lower())
        self.assertIn('export CUDA_VISIBLE_DEVICES=""', text)
        self.assertIn('export NVIDIA_VISIBLE_DEVICES="void"', text)
        self.assertNotIn("nextflow -version", text)
        self.assertNotIn("nextflow run", text)
        self.assertEqual(text.count('"$NEXTFLOW" -log'), 3)
        self.assertEqual(text.count('[[ "$(command -v nextflow)" == "$NEXTFLOW" ]]'), 2)
        self.assertEqual(text.count('PATH="$TOOL_BIN:$PATH" command -v nextflow'), 2)
        self.assertIn(
            'readonly NEXTFLOW_VERSION="26.04.6"',
            text,
        )
        self.assertIn(
            'readonly NEXTFLOW_SHA256="182a63c74074e2dc7956ffa3c8cd59de952ed2c44394e21faf5e1736b945444c"',
            text,
        )
        self.assertIn(
            'readonly V1_COMMIT_EXPECTED="032c1268fa7fdcadc48087055066d7a9fc59bd89"',
            text,
        )
        self.assertIn(
            'readonly SAMURAI_COMMIT_EXPECTED="6a901940288b008237703c6b181d447e7dee4fcf"',
            text,
        )
        self.assertIn("refs/tags/${V1_TAG}^{commit}", text)
        self.assertIn("samurai-container-identities.tsv", text)
        self.assertIn("samurai-nextflow-audit.config", text)
        self.assertIn("oncotracer-samurai-trace-audit-v1", text)
        self.assertIn("from combine_nested_samurai_traces import combine_root", text)
        self.assertIn("from contextlib import redirect_stdout", text)
        self.assertIn("with redirect_stdout(sys.stderr):", text)
        self.assertIn("from verify_nested_samurai import find_compat_marker", text)
        self.assertIn("v1-ichorcna-plot-compat-SHA256SUMS", text)
        self.assertIn("withName: ICHORCNA_RUN", text)
        self.assertIn('"evidence_mode": "complete-combined-trace"', text)
        self.assertNotIn("exact-ont-final-resume-trace", text)
        self.assertIn('"contract_containers": sorted(expected_images[mode])', text)
        self.assertIn('"task_hash": task_hash', text)
        self.assertIn('"relative_path": marker_relative.as_posix()', text)
        self.assertIn("executor.queueSize = 4", text)
        self.assertIn("oncotracer_nested_audit_policy_sha256", text)
        self.assertNotIn("env.ONCOTRACER_NESTED_AUDIT_POLICY_SHA256", text)
        self.assertIn("cache = false", text)
        self.assertIn("$REPORT_DIR/frozen-v1.1-quickstart1-$SESSION_ID", text)
        self.assertIn("$REPORT_DIR/frozen-v1.1-quickstart2-$SESSION_ID", text)
        self.assertNotRegex(text, r"(?m)^\s+-resume\s*$")
        self.assertNotIn("selected = max(traces", text)
        self.assertIn('"container"', text)
        self.assertIn("unresolved or forbidden SAMURAI container", text)
        for expected_rows in (
            "illumina 12",
            "ont 10",
            "illumina 32",
        ):
            self.assertGreaterEqual(text.count(expected_rows), 2, expected_rows)
        for digest in (
            "e194048df39c3145d9b4e0a14f4da20b59d59250465b6f2a9cb698445fd45900",
            "fb6135876beca3059ed1414d5082833d5bbf1fb3f0f64e51ca8b29fb47adaa75",
            "c6240b1bcc57de07d9a92373f6fad080870bba0075be6cd25c6d37179d928c72",
            "39fae3f3a2edb8cb174b3ffade1741b6b1ec850a323b4f7a0dca6908f2e49cf8",
        ):
            self.assertIn(digest, text)
        self.assertGreaterEqual(text.count("-c tar.umask=0002 archive"), 4)
        self.assertGreaterEqual(
            text.count("key=lambda candidate: candidate.relative_to(root).as_posix()"),
            2,
        )
        self.assertIn(
            'umask 0002\n      git -C "$REPOSITORY_ROOT" -c tar.umask=0002 archive',
            text,
        )
        self.assertIn(
            "carlosfarkas/oncotracer@sha256:4856aed020e1102f891b91de54d6acf365d6b8a57e2283a4f7b670b0bd5b07ed",
            text,
        )
        for environment in ("core", "qdnaseq", "ichorcna", "classifier", "gistic"):
            self.assertIn(f"ENV_ROOT/{environment}", text)
        for threshold in ("0.80", "0.90", "0.95", "0.98", "0.08"):
            self.assertIn(threshold, text)

        hosted_driver = (ROOT / "scripts/ci_native_parity.sh").read_text(
            encoding="utf-8"
        )
        self.assertEqual(
            hosted_driver.count('"$NEXTFLOW" -log "$NEXTFLOW_REPORT_ROOT/'), 3
        )
        self.assertIn("executor.queueSize = 4", hosted_driver)
        self.assertIn("seal_nested_config", hosted_driver)
        self.assertIn("oncotracer_nested_audit_policy_sha256", hosted_driver)
        self.assertNotIn("env.ONCOTRACER_NESTED_AUDIT_POLICY_SHA256", hosted_driver)
        self.assertIn("cache = false", hosted_driver)
        self.assertNotIn("-resume 2>&1", hosted_driver)
        self.assertIn(
            'readonly NEXTFLOW_REPORT_ROOT="$REPORT_ROOT/frozen-v1.1-$PARITY_SESSION_ID"',
            hosted_driver,
        )

        self.assertIn('cd "$TMP_DIR"', text)
        self.assertIn('env -u PYTHONHOME -u PYTHONPATH "$BINARY" "$@"', text)
        self.assertIn(
            "'^Usage: gp_gistic2_from_seg -b base_dir -seg segmentation_file$'", text
        )
        self.assertIn("'^Usage: .*/readCounter \\[options\\] <BAM file>$'", text)
        self.assertGreaterEqual(text.count('[[ "$rc" -ne 1 ]]'), 2)
        self.assertIn('[[ "$rc" -ne 255 ]]', text)
        self.assertIn('[[ "${#mcr_roots[@]}" -ne 1 ]]', text)
        self.assertNotIn(
            "|| true",
            text[
                text.index("probe_picard() {") : text.index(
                    "action_install_environments() {"
                )
            ],
        )
        for evidence in (
            'cp -a "$LOG_DIR/."',
            'cp -a "$REPORT_DIR/."',
            'cp "$CONTEXT_DIR"/*-output-SHA256SUMS',
            "QDNAseq.hg38.100kbp.SR50.rds.provenance.tsv",
        ):
            self.assertIn(evidence, text)

    def test_server_doctor_requires_all_six_exact_environments_and_variant_probes(self) -> None:
        driver = (ROOT / "scripts/validate_v2_release.sh").read_text(encoding="utf-8")
        function = driver[driver.index("verify_doctor_record() {"):driver.index("\naction_install_environments() {")]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "envs"
            record_path = Path(directory) / "doctor.json"
            groups = ("core", "qdnaseq", "ichorcna", "classifier", "gistic", "variants")
            record = {
                "schema": "oncotracer-doctor-v1", "oncotracer_version": "8.0.0",
                "backend": "conda", "nextflow_required": False, "success": True,
                "source": {
                    "source_commit": "a" * 40, "source_sha256": "b" * 64,
                    "source_sha256_definition": "sha256(git -c tar.umask=0002 archive --format=tar COMMIT)",
                    "source_metadata_origin": "embedded", "source_tree_dirty": False, "success": True,
                },
                "prefixes": {group: {"path": str(Path(str(root) + "-variants") / "variants" if group == "variants" else root / group),
                                     "configured": True, "exists": True} for group in groups},
                "environments": {group: {"success": True, "probes": {}} for group in groups},
            }
            record["environments"]["core"]["probes"] = {name: {"success": True} for name in ("bwa", "samtools", "minimap2", "pigz", "picard")}
            record["environments"]["variants"]["probes"] = {name: {"success": True} for name in ("bcftools", "samtools", "freebayes", "gatk", "varlociraptor", "quilt2", "synthetic_call")}
            cases = [("complete", record, True)]
            for group in ("core", "variants"):
                missing = json.loads(json.dumps(record))
                missing["environments"].pop(group)
                missing["prefixes"].pop(group)
                cases.append(("missing-" + group, missing, False))
            wrong_prefix = json.loads(json.dumps(record))
            wrong_prefix["prefixes"]["variants"]["path"] = str(root / "variants")
            cases.append(("wrong-variant-prefix", wrong_prefix, False))
            for probe in ("quilt2", "synthetic_call"):
                failed = json.loads(json.dumps(record))
                failed["environments"]["variants"]["probes"][probe]["success"] = False
                cases.append(("failed-" + probe, failed, False))
            wrong_source = json.loads(json.dumps(record))
            wrong_source["source"]["source_commit"] = "c" * 40
            cases.append(("foreign-source", wrong_source, False))
            for name, payload, accepted in cases:
                with self.subTest(name=name):
                    record_path.write_text(json.dumps(payload), encoding="utf-8")
                    command = 'set -Eeuo pipefail\nSOURCE_COMMIT="$1"\nSOURCE_SHA256="$2"\nENV_ROOT="$3"\n' + function + '\nverify_doctor_record "$4"\n'
                    result = subprocess.run(["bash", "-c", command, "doctor-test", "a" * 40, "b" * 64, str(root), str(record_path)], capture_output=True, text=True)
                    self.assertEqual(result.returncode == 0, accepted, result.stderr)

    def test_server_validation_tree_manifests_are_complete_and_self_safe(self) -> None:
        driver = (ROOT / "scripts/validate_v2_release.sh").read_text(encoding="utf-8")
        start = driver.index("write_tree_manifest() {")
        end = driver.index("\nverify_reference_directory() {", start)
        helpers = driver[start:end]

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tree = root / "tree"
            scratch = root / "scratch"
            tree.mkdir()
            scratch.mkdir()
            manifest = tree / "SHA256SUMS"
            completed = subprocess.run(
                [
                    "bash",
                    "-c",
                    f"""set -Eeuo pipefail
TMP_DIR="$1"
tree="$2"
manifest="$3"
{helpers}

printf 'original\n' > "$tree/payload.txt"
write_tree_manifest "$tree" "$manifest" SHA256SUMS
verify_tree_manifest "$tree" "$manifest"
if grep -Fq './SHA256SUMS' "$manifest"; then
  printf 'manifest included itself or its temporary file\n' >&2
  exit 91
fi

cp "$manifest" "$TMP_DIR/first-manifest"
write_tree_manifest "$tree" "$manifest" SHA256SUMS
cmp -s "$manifest" "$TMP_DIR/first-manifest"

printf 'unrecorded\n' > "$tree/extra.txt"
if verify_tree_manifest "$tree" "$manifest"; then
  printf 'verification accepted an unrecorded file\n' >&2
  exit 92
fi
rm -f "$tree/extra.txt"

printf 'changed\n' > "$tree/payload.txt"
if verify_tree_manifest "$tree" "$manifest"; then
  printf 'verification accepted changed file content\n' >&2
  exit 93
fi
write_tree_manifest "$tree" "$manifest" SHA256SUMS
verify_tree_manifest "$tree" "$manifest"

rm -f "$tree/payload.txt"
if verify_tree_manifest "$tree" "$manifest"; then
  printf 'verification accepted a missing file\n' >&2
  exit 94
fi
""",
                    "manifest-regression",
                    str(scratch),
                    str(tree),
                    str(manifest),
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(
                completed.returncode, 0, completed.stdout + completed.stderr
            )


if __name__ == "__main__":
    unittest.main()
