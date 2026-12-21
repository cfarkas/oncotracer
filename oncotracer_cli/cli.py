#!/usr/bin/env python3
"""Global native command-line interface for OncoTracer."""

from __future__ import annotations

from .sample_resources import parallel_value, parallel_argument

import argparse
import contextlib
import csv
import difflib
import io
import json
import os
import re
import tempfile
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Callable, Mapping, Sequence

from . import __version__
from .reporting import detail, is_active, operation, status
from .setup import add_setup_commands
from .web import add_web_command
from .results import add_results_command
from .report_command import add_reports_command
from .paper_report_command import add_paper_report_command
from .variant_command import add_variants_command
from .system_check import add_system_command
from .uninstall import add_uninstall_command
from .reference_bundle import (
    add_reference_command,
    ensure_prebuilt_reference,
    reference_is_present,
)
from .engine import Toolchain, run_native
from .install_safety import (
    install_conda_managed,
    install_sif_managed,
    installer_cli_target_arguments,
    managed_conda_runtime_lock,
    managed_variants_runtime_lock,
    managed_sibling_base,
    managed_sif_runtime_lock,
    verify_managed_sif_runtime,
)
from .provenance import ProvenanceError, get_provenance
from .runtime import (
    OncoTracerError,
    OncoTracerPartialFailure,
    OncoTracerCommandError,
    atomic_write_json,
    atomic_write_text,
    download,
    isolated_payload_cache,
    load_flat_yaml,
    require_command,
    require_file,
    runtime_root,
    sha256_file,
    utc_now,
)

DEFAULT_IMAGE = "carlosfarkas/oncotracer:8.0.0"
CONFIG_SCHEMA = "oncotracer-install-config-v1"


def _config_home() -> Path:
    return (
        Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "oncotracer"
    )


def _data_home() -> Path:
    return (
        Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
        / "oncotracer"
        / __version__
    )


def _config_file() -> Path:
    return _config_home() / "config.json"


def _load_install_config() -> dict[str, object]:
    path = _config_file()
    if not path.is_file():
        return {}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise OncoTracerError(
            f"invalid installation config: {path}: {error}"
        ) from error
    return value if isinstance(value, dict) else {}


def _save_install_config(value: dict[str, object]) -> None:
    value = dict(value)
    value["schema"] = CONFIG_SCHEMA
    value["oncotracer_version"] = __version__
    value["updated_at"] = utc_now()
    atomic_write_json(_config_file(), value)


def _run(
    command: Sequence[str | Path], *, cwd: Path | None = None, dry_run: bool = False,
    log_command: bool = True,
) -> None:
    argv = [str(item) for item in command]
    if log_command:
        detail(f"OncoTracer command: {shlex.join(argv)}", file=sys.stderr, flush=True, echo=dry_run)
    if dry_run:
        return
    status(f"Running {Path(argv[0]).name}")
    completed = subprocess.run(
        argv, cwd=cwd, check=False,
        **({"capture_output": True, "text": True} if is_active()
           else {"stdout": sys.stderr, "stderr": sys.stderr})
    )
    if completed.stdout:
        detail(completed.stdout, end="")
    if completed.stderr:
        detail(completed.stderr, end="")
    if completed.returncode:
        raise OncoTracerCommandError(
            f"command failed with exit code {completed.returncode}: {shlex.join(argv)}",
            completed.returncode,
        )


def _conda_prefixes(prefix: Path | None = None) -> dict[str, Path]:
    base = Path(
        os.path.abspath(os.fspath((prefix or (_data_home() / "envs")).expanduser()))
    )
    return {
        **{name: base / name for name in ("core", "qdnaseq", "ichorcna", "classifier", "gistic")},
        "variants": managed_sibling_base(base, "variants") / "variants",
    }


def _install_conda(
    root: Path, args: argparse.Namespace, *, save: bool = True
) -> dict[str, object]:
    from .variant_installer import _executable
    conda = _executable("conda") or (
        "conda" if args.dry_run else require_command("conda")
    )
    base = Path(args.prefix) if args.prefix else (_data_home() / "envs")
    with installer_cli_target_arguments(base):
        prefixes = install_conda_managed(
            root,
            base,
            conda=conda,
            force=args.force,
            dry_run=args.dry_run,
            gpu=getattr(args, 'gpu', False),
        )
    result: dict[str, object] = {
        "backend": "conda",
        "core_prefix": str(prefixes["core"]),
        "qdnaseq_prefix": str(prefixes["qdnaseq"]),
        "ichorcna_prefix": str(prefixes["ichorcna"]),
        "classifier_prefix": str(prefixes["classifier"]),
        "gistic_prefix": str(prefixes["gistic"]),
        "variants_prefix": str(prefixes["variants"]),
    }
    for name in ('gpu-reports', 'gpu-clair3'):
        if name in prefixes:
            result[name.replace('-', '_') + '_prefix'] = str(prefixes[name])
    if save and not args.dry_run:
        _save_install_config(result)
    return result


def _install_container(args: argparse.Namespace, *, backend: str, save: bool = True) -> dict[str, object]:
    from .container_runtime import image_reference
    docker = shutil.which(backend) or (backend if args.dry_run else require_command(backend))
    image = image_reference(args.image, backend)
    _run([docker, "info"], dry_run=args.dry_run)
    if getattr(args, "no_pull", False):
        _run([docker, "image", "inspect", image], dry_run=args.dry_run)
    else:
        _run([docker, "pull", image], dry_run=args.dry_run)
    _run(
        [docker, "run", "--rm",
         image, "doctor", "--backend", "host"],
        dry_run=args.dry_run,
    )
    result: dict[str, object] = {"backend": backend, "image": image}
    if save and not args.dry_run:
        _save_install_config(result)
    return result


def _install_docker(args: argparse.Namespace, *, save: bool = True) -> dict[str, object]:
    return _install_container(args, backend="docker", save=save)


def _singularity_command() -> str:
    return shutil.which("apptainer") or shutil.which("singularity") or ""


def _install_singularity(args: argparse.Namespace, *, save: bool = True) -> dict[str, object]:
    executable = _singularity_command() or ("apptainer" if args.dry_run else "")
    if not executable:
        raise OncoTracerError("Apptainer or Singularity is required for --singularity")
    image = args.image or DEFAULT_IMAGE
    destination = (
        Path(args.sif)
        if args.sif
        else (_data_home() / "images" / "oncotracer-2.3.0.sif")
    )
    with installer_cli_target_arguments(destination):
        installed = install_sif_managed(
            destination,
            executable=executable,
            image=image,
            force=args.force,
            dry_run=args.dry_run,
        )
    result: dict[str, object] = {
        **installed,
        "backend": "singularity",
        "singularity_command": executable,
    }
    if save and not args.dry_run:
        _save_install_config(result)
    return result


def _install_poetry(root: Path, args: argparse.Namespace, *, save: bool = True) -> dict[str, object]:
    poetry = shutil.which("poetry") or (
        "poetry" if args.dry_run else require_command("poetry")
    )
    conda = shutil.which("conda") or (
        "conda" if args.dry_run else require_command("conda")
    )
    base = Path(args.prefix) if args.prefix else (_data_home() / "envs")
    with installer_cli_target_arguments(base):
        prefixes = install_conda_managed(
            root,
            base,
            conda=conda,
            force=args.force,
            dry_run=args.dry_run,
            poetry=poetry,
            gpu=getattr(args, 'gpu', False),
        )
    result: dict[str, object] = {
        "backend": "poetry",
        "repository": str(root),
        "poetry_prefix": str(managed_sibling_base(base, "poetry") / "poetry-runtime"),
        "scientific_backend": "conda",
        **{f"{name.replace('-', '_')}_prefix": str(path) for name, path in prefixes.items()},
    }
    if save and not args.dry_run:
        _save_install_config(result)
    return result


def command_install(args: argparse.Namespace) -> int:
    selected = [
        name
        for name in ("docker", "singularity", "poetry", "conda")
        if getattr(args, name, False)
    ]
    if len(selected) != 1:
        raise OncoTracerError(
            "install requires exactly one backend flag: --docker, --singularity, --poetry, or --conda"
        )
    backend = selected[0]
    provided = {
        "--prefix": args.prefix is not None,
        "--image": args.image is not None,
        "--sif": args.sif is not None,
        "--force": bool(args.force),
        "--root": args.root is not None,
        "--no-pull": bool(getattr(args, "no_pull", False)),
        "--gpu": bool(getattr(args, 'gpu', False)),
    }
    allowed = {
        "conda": {"--prefix", "--force", "--root", "--gpu"},
        "poetry": {"--prefix", "--force", "--root", "--gpu"},
        "docker": {"--image", "--no-pull", "--gpu"},
        "singularity": {"--image", "--sif", "--force"},
    }[backend]
    irrelevant = sorted(
        flag for flag, present in provided.items() if present and flag not in allowed
    )
    if irrelevant:
        raise OncoTracerError(
            f"install --{backend} does not accept backend-irrelevant option(s): "
            f"{', '.join(irrelevant)}"
        )
    if getattr(args, 'gpu', False) and not args.dry_run:
        from .gpu_runtime import inventory
        if not inventory():
            raise OncoTracerError('GPU installation requires a visible NVIDIA GPU with a working driver')
    with operation(
        f"{'Previewing' if args.dry_run else 'Preparing'} {backend} tools",
        verbose=getattr(args, "verbose", False),
        log_dir=None if args.dry_run else _data_home() / "logs",
        log_file=getattr(args, "log_file", None) if not args.dry_run else None,
    ):
        from .user_launcher import install_transaction

        launcher_context = (
            contextlib.nullcontext(None)
            if getattr(args, "no_launcher", False)
            else install_transaction(dry_run=args.dry_run)
        )
        with launcher_context as launcher:
            if backend == "conda":
                result = _install_conda(runtime_root(args.root), args, save=False)
            elif backend == "docker":
                result = _install_docker(args, save=False)
            elif backend == "singularity":
                result = _install_singularity(args, save=False)
            else:
                result = _install_poetry(runtime_root(args.root), args, save=False)
            if getattr(args, 'gpu', False) and not args.dry_run:
                from .gpu_runtime import doctor_gpu
                gpu_check = doctor_gpu(backend, result, image=result.get('image'))
                if not gpu_check['success']:
                    raise OncoTracerError('GPU installation checks failed: ' + str(gpu_check))
                result['gpu_validation'] = gpu_check
            if launcher is not None:
                result["global_launcher"] = launcher.publish(result)
            if not args.dry_run:
                _save_install_config(result)
    launcher_result = result.get("global_launcher")
    if launcher_result and not getattr(args, "json", False):
        verb = "Would publish" if args.dry_run else "Command"
        print(f"{verb}: {launcher_result['path']}")
        if not launcher_result["path_ready"]:
            directory = str(Path(launcher_result["path"]).parent)
            print("Add this directory to PATH in your shell or login configuration:")
            print(f'  export PATH={shlex.quote(directory)}:"$PATH"')
    if getattr(args, "json", False):
        print(json.dumps(result, indent=2, sort_keys=True))
    elif args.dry_run:
        print("Installation preview complete. No tools were installed.")
    else:
        print(f"OncoTracer {__version__}: {backend} tools are ready.")
        for name in ("core", "qdnaseq", "ichorcna", "classifier", "gistic"):
            if result.get(name + "_prefix"):
                print(f"  OK  {name}")
        print("Next: oncotracer setup (opens the local browser)")
    return 0


def _backend_from(args: argparse.Namespace) -> str:
    if getattr(args, "backend", None):
        return str(args.backend)
    config = _load_install_config()
    return str(config.get("backend") or "host")


def _project_mounts(config_path: Path) -> list[Path]:
    config = load_flat_yaml(config_path)
    candidates = [config_path.parent]
    for key in (
        "lpwgs_root",
        "outdir",
        "illumina_samplesheet",
        "ont_folder",
        "ont_normal_folder",
        "pathology_csv",
        "methylation_pod5_dir",
        "methylation_moves_bam",
        "methylation_rockfish_model",
        "methylation_rockfish_source",
        "methylation_rockfish_python",
        "methylation_dorado_model",
        "methylation_dorado_modbase_model",
        "sturgeon_executable",
        "sturgeon_model",
        "sturgeon_probes",
        "marlin_rscript",
        "marlin_python",
        "marlin_model",
        "marlin_features",
        "marlin_class_annotations",
        "marlin_probe_bed",
    ):
        value = config.get(key)
        if not value:
            continue
        path = Path(str(value)).expanduser().resolve()
        candidates.append(path.parent if key == "outdir" else (path if path.is_dir() else path.parent))
    roots: list[Path] = []
    for candidate in sorted(set(candidates), key=lambda item: len(item.parts)):
        if any(candidate == root or root in candidate.parents for root in roots):
            continue
        roots.append(candidate)
    return roots


def _managed_conda_base(config: dict[str, object], *, require_poetry: bool) -> Path:
    prefixes = _configured_native_prefixes(config)
    if any(prefix is None for prefix in prefixes.values()):
        missing = sorted(name for name, prefix in prefixes.items() if prefix is None)
        raise OncoTracerError(
            f"managed runtime configuration lacks prefix(es): {', '.join(missing)}"
        )
    core = prefixes["core"]
    assert core is not None
    base = core.parent
    for name, prefix in prefixes.items():
        expected = managed_sibling_base(base, "variants") / name if name == "variants" else base / name
        if prefix != expected:
            raise OncoTracerError(
                f"managed runtime {name} prefix is not the fixed child of {base}: {prefix}"
            )
    poetry = config.get("poetry_prefix")
    poetry_base = managed_sibling_base(base, "poetry")
    expected_poetry = (poetry_base if os.path.lexists(poetry_base) else base) / "poetry-runtime"
    if require_poetry and (not poetry or Path(str(poetry)).expanduser().resolve() != expected_poetry):
        raise OncoTracerError(f"Poetry runtime is not configured at the fixed managed child {expected_poetry}")
    return base


def _managed_install_backend(
    config: dict[str, object], requested_backend: str
) -> str | None:
    """Return the ownership-managed backend, excluding external/container layouts."""
    if requested_backend in {"conda", "poetry"}:
        return requested_backend
    configured = config.get("backend")
    return str(configured) if configured in {"conda", "poetry"} else None


def _native_environment(config: dict[str, object]) -> dict[str, str]:
    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    if config.get("core_prefix"):
        core = Path(str(config["core_prefix"])).expanduser().resolve()
        environment["ONCOTRACER_CORE_PREFIX"] = str(core)
        environment["PATH"] = f"{core / 'bin'}{os.pathsep}{environment.get('PATH', '')}"
    if config.get("qdnaseq_prefix"):
        environment["ONCOTRACER_QDNASEQ_PREFIX"] = str(config["qdnaseq_prefix"])
    if config.get("ichorcna_prefix"):
        environment["ONCOTRACER_ICHORCNA_PREFIX"] = str(config["ichorcna_prefix"])
    if config.get("classifier_prefix"):
        environment["ONCOTRACER_CLASSIFIER_PREFIX"] = str(config["classifier_prefix"])
    if config.get("gistic_prefix"):
        environment["ONCOTRACER_GISTIC_PREFIX"] = str(config["gistic_prefix"])
    for name in ('gpu_reports', 'gpu_clair3'):
        if config.get(name + '_prefix'):
            environment['ONCOTRACER_' + name.upper() + '_PREFIX'] = str(config[name + '_prefix'])
    return environment


def _run_host(config_path: Path, args: argparse.Namespace) -> Path:
    install = _load_install_config()
    backend = _backend_from(args)
    lock = contextlib.nullcontext()
    managed_backend = _managed_install_backend(install, backend)
    if not args.dry_run and managed_backend is not None:
        require_poetry = managed_backend == "poetry"
        base = _managed_conda_base(install, require_poetry=require_poetry)
        lock = managed_conda_runtime_lock(
            base, require_poetry=require_poetry, semantic=False
        )
    from .variant_runtime import managed_variant_runtime, variant_runtime_backend
    selection_config = load_flat_yaml(config_path)
    variants_lock = (contextlib.nullcontext() if args.dry_run else managed_variant_runtime(
        selection_config, mode=str(selection_config.get("mode") or ""),
        backend=backend, install_config=install, semantic=False))
    with lock, variant_runtime_backend(backend), variants_lock, contextlib.ExitStack() as gpu_locks:
        from .gpu_runtime import enabled as gpu_enabled
        if not args.dry_run and managed_backend and gpu_enabled(selection_config, args.gpu) and selection_config.get('run_variants'):
            from .install_safety import managed_gpu_runtime_lock
            family = 'gpu-reports' if selection_config.get('mode') == 'illumina' else 'gpu-clair3'
            gpu_locks.enter_context(managed_gpu_runtime_lock(install, family))
        old = os.environ.copy()
        try:
            os.environ.update(_native_environment(install))
            return run_native(
                config_path,
                root=Path(args.root).expanduser().resolve() if args.root else None,
                threads=args.threads,
                parallel_samples=getattr(args, "parallel_samples", None),
                merge_vcfs=getattr(args, "variant_merge_vcfs", None),
                one_cpu_per_sample=getattr(args, "variant_one_cpu_per_sample", None),
                storage_mode=getattr(args, "variant_storage_mode", None),
                cna_profile=getattr(args, "cna_profile", None),
                resource_mode=getattr(args, "variant_resource_mode", None),
                force=args.force if args.force else None,
                dry_run=args.dry_run,
                methylation=args.methylation,
                methylation_classifier=args.methylation_classifier,
                methylation_caller=getattr(args, "methylation_caller", None),
                methylation_pod5_dir=Path(args.pod5_dir) if args.pod5_dir else None,
                methylation_gpu=args.gpu,
                methylation_modbam=(
                    Path(args.modbam) if getattr(args, "modbam", None) else None
                ),
                methylation_only=getattr(args, "methylation_only", None),
            )
        finally:
            os.environ.clear()
            os.environ.update(old)


def _preflight_host_runtime(config_path: Path, args: argparse.Namespace) -> None:
    """Check installed tools before reference transfers or genomic analysis.

    Execution still authenticates the environment again in ``_run_host``.
    Dry-runs remain configuration-only and require no installed tools.
    """
    if args.dry_run:
        return
    install = _load_install_config()
    managed_backend = _managed_install_backend(install, _backend_from(args))
    lock = contextlib.nullcontext()
    if managed_backend is not None:
        require_poetry = managed_backend == "poetry"
        base = _managed_conda_base(install, require_poetry=require_poetry)
        lock = managed_conda_runtime_lock(
            base, require_poetry=require_poetry, semantic=True
        )
    print("Checking environment readiness before reference preparation and analysis…", flush=True)
    from .variant_runtime import managed_variant_runtime, variant_runtime_backend
    selection_config = load_flat_yaml(config_path)
    with lock, variant_runtime_backend(_backend_from(args)), managed_variant_runtime(
        selection_config, mode=str(selection_config.get("mode") or ""),
        backend=_backend_from(args), install_config=install, semantic=True
    ):
        old = os.environ.copy()
        try:
            os.environ.update(_native_environment(install))
            from .variants import resolve_variant_request, preflight_variant_tools

            config = load_flat_yaml(config_path)
            toolchain = Toolchain.from_environment()
            mode = str(config.get("mode", ""))
            core_tools = {"samtools", "pigz"}
            core_tools.update({"bwa", "picard"} if mode == "illumina" else {"minimap2"})
            core = _probe_core(toolchain.core_prefix, toolchain, names=core_tools)
            if not core["success"]:
                failed = [name for name, probe in core["probes"].items() if not probe["success"]]
                raise OncoTracerError("Environment readiness failed for core tool(s): " + ", ".join(failed))
            request = resolve_variant_request(config, mode=mode)
            if request is not None:
                preflight_variant_tools(request, toolchain)
        finally:
            os.environ.clear()
            os.environ.update(old)
    print("Environment readiness checks passed. Preparing reference and analysis…", flush=True)


def _run_container(config_path: Path, args: argparse.Namespace, *, backend: str) -> None:
    from .container_runtime import image_reference, user_arguments
    docker = shutil.which(backend) or (backend if args.dry_run else require_command(backend))
    install = _load_install_config()
    config = load_flat_yaml(config_path)
    image = image_reference(args.image or config.get("docker_image") or install.get("image"), backend)
    from .docker_runtime import (docker_mounts, docker_resource_environment,
                                 validate_docker_variants, variants_enabled)
    methylation = _methylation_requested(config_path, args)
    effective_config = dict(config)
    if methylation:
        effective_config['methylation'] = True
        for argument, key in (('modbam', 'methylation_modbam'), ('pod5_dir', 'methylation_pod5_dir'),
                              ('methylation_classifier', 'methylation_classifier'), ('methylation_caller', 'methylation_caller')):
            value = getattr(args, argument, None)
            if value is not None:
                effective_config[key] = value
    enabled = variants_enabled(config)
    validate_docker_variants(config)
    command: list[str | Path] = [
        docker,
        "run",
        "--rm",
        *user_arguments(backend),
    ]
    command.extend(["--env", "HOME=/tmp", "--env", "MPLCONFIGDIR=/tmp/matplotlib"])
    from .gpu_runtime import docker_arguments
    from .gpu_runtime import methylation_enabled
    device_config = dict(effective_config)
    if methylation and args.gpu is None and methylation_enabled(effective_config):
        device_config['gpu_usage'] = True
    command.extend(docker_arguments(device_config, args.gpu, create=not args.dry_run, backend=backend))
    if enabled or methylation:
        environment = docker_resource_environment(effective_config, backend=backend)
        for key, value in environment.items():
            command.extend(["--env", f"{key}={value}"])
        command.extend(["--workdir", Path.cwd()])
        for mount, access in docker_mounts(config_path, environment=environment, create=not args.dry_run, image=image, backend=backend, config_override=effective_config):
            command.extend(["--volume", f"{mount}:{mount}:{access}"])
        if enabled:
            # Fail early if the selected image lacks callers/resources, before an
            # expensive alignment. Execute image code, never the mounted host tree.
            preflight = [*command, "--entrypoint", "/opt/conda/bin/python", image, "-I", "-c",
                         "import sys; sys.path.insert(0, '/opt/oncotracer'); "
                         "from oncotracer_cli.docker_runtime import preflight; preflight(sys.argv[1])",
                         config_path]
            _run(preflight, dry_run=args.dry_run)
    else:
        for mount in _project_mounts(config_path):
            command.extend(["--volume", f"{mount}:{mount}"])
    command.extend(
        [image, "internal-run", "--config", config_path, "--backend", "host"]
    )
    if args.threads:
        command.extend(["--threads", str(args.threads)])
    if getattr(args, "parallel_samples", None) is not None:
        command.extend(["--parallel-samples", str(args.parallel_samples)])
    if getattr(args, "variant_one_cpu_per_sample", None):
        command.append("--one-cpu-per-sample")
    if getattr(args, "variant_merge_vcfs", None) is not None:
        command.append("--merge-vcfs" if args.variant_merge_vcfs else "--no-merge-vcfs")
    if getattr(args, "cna_profile", None) is not None:
        command.extend(["--cna-profile", args.cna_profile])
    if getattr(args, "variant_storage_mode", None) is not None:
        command.extend(["--storage-mode", args.variant_storage_mode])
    if getattr(args, "variant_resource_mode", None) is not None:
        command.extend(["--resource-mode", args.variant_resource_mode])
    if args.force:
        command.append("--force")
    if getattr(args, "methylation_only", False):
        command.append("--methylation-only")
    if getattr(args, "modbam", None):
        command.extend(["--modbam", Path(args.modbam).expanduser().resolve()])
    if args.methylation:
        command.append("--methylation")
    if getattr(args, "methylation_caller", None):
        command.extend(["--methylation-caller", args.methylation_caller])
    if args.methylation_classifier:
        command.append(f"--{args.methylation_classifier}")
    if args.pod5_dir:
        command.extend(["--pod5-dir", Path(args.pod5_dir).expanduser().resolve()])
    if args.gpu:
        command.append("--gpu")
    elif args.gpu is False:
        command.append("--cpu")
    if getattr(args, 'gpu_wait_hours', None) is not None:
        command.extend(['--gpu-wait-hours', str(args.gpu_wait_hours)])
    outdir = Path(str(config["outdir"])).expanduser().absolute() if config.get("outdir") else None
    config_sha256 = sha256_file(config_path) if outdir is not None else ""
    manifest_path = outdir / "06_workflow_summary/native_run_manifest.json" if outdir is not None else None
    try:
        prior_manifest_mtime = manifest_path.stat().st_mtime_ns if manifest_path is not None else None
    except OSError:
        prior_manifest_mtime = None
    try:
        _run(command, dry_run=args.dry_run)
    except OncoTracerCommandError as error:
        # Exit 2 also represents genuine failure. Only a newly finalized,
        # hash-verified partial result from this config changes presentation.
        from .run_completion import published_native_partial
        if (error.returncode == 2 and outdir is not None
                and published_native_partial(outdir, config_sha256, prior_manifest_mtime)):
            outcome = OncoTracerPartialFailure(
                f"{backend.capitalize()} analysis retained completed results; requested branches remain incomplete.", outdir
            )
            outcome.terminal_reported = True  # The container already printed its verified final table.
            raise outcome from error
        raise


def _run_docker(config_path: Path, args: argparse.Namespace) -> None:
    return _run_container(config_path, args, backend="docker")


def _run_singularity(config_path: Path, args: argparse.Namespace) -> None:
    from .gpu_runtime import enabled
    if enabled(load_flat_yaml(config_path), args.gpu):
        raise OncoTracerError('Reserved GPU execution requires Docker or native Conda/Poetry tools; use --cpu for Apptainer/Singularity')
    install = _load_install_config()
    executable = str(
        install.get("singularity_command")
        or _singularity_command()
        or ("apptainer" if args.dry_run else "")
    )
    if not executable:
        raise OncoTracerError("Apptainer or Singularity is required")
    sif_value = args.sif or install.get("sif")
    if not sif_value and not args.dry_run:
        raise OncoTracerError(
            "no SIF is configured; run 'oncotracer install --singularity'"
        )
    sif_candidate = (
        Path(str(sif_value or "/path/to/oncotracer-2.3.0.sif")).expanduser().resolve()
    )
    sif = (
        sif_candidate if args.dry_run else require_file(sif_candidate, "OncoTracer SIF")
    )
    from .sif_runtime import isolated_sif_command, sif_project_alias_mounts, sif_read_mounts
    reads = sif_read_mounts(config_path)
    mounts = [(mount, "rw") for mount in _project_mounts(config_path)]
    mounts += sif_project_alias_mounts(config_path) + reads
    command: list[str | Path] = []
    command.extend(
        [
            sif,
            "oncotracer",
            "internal-run",
            "--config",
            config_path,
            "--backend",
            "host",
        ]
    )
    if args.threads:
        command.extend(["--threads", str(args.threads)])
    if getattr(args, "parallel_samples", None) is not None:
        command.extend(["--parallel-samples", str(args.parallel_samples)])
    if getattr(args, "variant_one_cpu_per_sample", None):
        command.append("--one-cpu-per-sample")
    if getattr(args, "variant_merge_vcfs", None) is not None:
        command.append("--merge-vcfs" if args.variant_merge_vcfs else "--no-merge-vcfs")
    if getattr(args, "cna_profile", None) is not None:
        command.extend(["--cna-profile", args.cna_profile])
    if getattr(args, "variant_storage_mode", None) is not None:
        command.extend(["--storage-mode", args.variant_storage_mode])
    if getattr(args, "variant_resource_mode", None) is not None:
        command.extend(["--resource-mode", args.variant_resource_mode])
    if args.force:
        command.append("--force")
    if args.methylation:
        command.append("--methylation")
    if getattr(args, "methylation_caller", None):
        command.extend(["--methylation-caller", args.methylation_caller])
    if args.methylation_classifier:
        command.append(f"--{args.methylation_classifier}")
    if args.pod5_dir:
        command.extend(["--pod5-dir", Path(args.pod5_dir).expanduser().resolve()])
    if args.gpu:
        command.append("--gpu")
    with isolated_sif_command(executable, mounts=mounts, cwd=Path.cwd()) as prefix:
        if args.dry_run:
            _run(prefix + command, dry_run=True)
        else:
            with managed_sif_runtime_lock(sif, executable=executable, semantic=False):
                _run(prefix + command)


def _methylation_requested(config_path: Path, args: argparse.Namespace) -> bool:
    if any(
        getattr(args, key, None)
        for key in (
            "methylation_only",
            "modbam",
            "pod5_dir",
            "methylation_classifier",
        )
    ):
        return True
    config = load_flat_yaml(config_path)
    if str(config.get("methylation_only") or "").strip().lower() in {
        "true",
        "yes",
        "on",
        "1",
    }:
        return True
    if args.methylation is not None:
        return bool(args.methylation)
    value = config.get("methylation")
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in {"true", "yes", "on", "1"}


def _prepare_configured_hg38(config_path: Path, args: argparse.Namespace) -> None:
    """Supply the configured reference before either a host or container run.

    The saved YAML is unchanged, so all backends use the same normal reference
    lookup and resume identity. Dry-runs never fetch even the remote manifest.
    """
    digest = sha256_file(config_path)
    config = load_flat_yaml(config_path)
    automatic = config.get("hg38_auto_download", False)
    if not isinstance(automatic, bool):
        raise OncoTracerError("hg38_auto_download must be true or false")
    if not automatic or args.dry_run:
        return
    value = config.get("lpwgs_root")
    if not value:
        raise OncoTracerError(
            "automatic hg38 download requires lpwgs_root in the configuration"
        )
    parent = Path(str(value)).expanduser().resolve()
    if reference_is_present(parent):
        return
    backend = _backend_from(args)
    if backend in {"docker"}:
        require_command(backend)
    elif backend in {"singularity", "apptainer"}:
        install = _load_install_config()
        if not (install.get("singularity_command") or _singularity_command()):
            raise OncoTracerError("Apptainer or Singularity is required")
        sif = args.sif or install.get("sif")
        if not sif:
            raise OncoTracerError(
                "no SIF is configured; run 'oncotracer install --singularity'"
            )
        require_file(Path(str(sif)).expanduser().resolve(), "OncoTracer SIF")
    # Validate inputs, options and output ownership before a large transfer.
    preview = argparse.Namespace(**vars(args))
    preview.dry_run = True
    with contextlib.redirect_stdout(io.StringIO()):
        _run_host(config_path, preview)
    if sha256_file(config_path) != digest:
        raise OncoTracerError("configuration changed before hg38 download")
    cache = config.get("reference_download_cache")
    ensure_prebuilt_reference(
        parent, mode=str(config["mode"]),
        **({"download_cache": Path(str(cache)).expanduser().absolute()} if cache else {}),
    )
    if sha256_file(config_path) != digest:
        raise OncoTracerError(
            "configuration changed during hg38 download; check it before running again"
        )


def execute_run(config_path: Path, args: argparse.Namespace) -> Path | None:
    from .terminal_progress import terminal_session
    from .gpu_runtime import queue_wait, wait_hours
    config = load_flat_yaml(require_file(config_path, 'OncoTracer YAML config'))
    try:
        hours = wait_hours(config.get('gpu_wait_hours', 120) if getattr(args, 'gpu_wait_hours', None) is None else args.gpu_wait_hours)
    except ValueError as error:
        raise OncoTracerError(str(error)) from error
    with queue_wait(config, hours), terminal_session(config_path, enabled=not args.dry_run):
        return _execute_run(config_path, args)


def _execute_run(config_path: Path, args: argparse.Namespace) -> Path | None:
    config_path = require_file(config_path, "OncoTracer YAML config")
    if not args.dry_run and getattr(args, "command", None) != "internal-run":
        from .project_resume import has_recorded_outputs, resume_project, audit_intermediates, audit_summary
        if config_path.name == "run.yml" and config_path.parent.name == "config" and has_recorded_outputs(config_path.parent.parent):
            with operation("Verifying saved project and installed environment", verbose=getattr(args, "verbose", False)):
                result = resume_project(config_path.parent.parent, backend=getattr(args, "backend", None), image=getattr(args, "image", None))
            args.backend = result["backend"]
            with operation("Checking saved intermediate files", verbose=getattr(args, "verbose", False)):
                audit = audit_intermediates(config_path.parent.parent)
            print(audit_summary(audit), flush=True)
    backend = _backend_from(args)
    if backend in {"singularity", "apptainer"}:
        requested = load_flat_yaml(config_path).get("run_variants", False)
        if str(requested).strip().lower() not in {"false", "0", "no", "off", "", "none"}:
            raise OncoTracerError(
                "the optional variants branch requires backend host, conda, poetry, docker; "
                "integrated variants are not supported by the Singularity backend"
            )
    if backend in {"singularity", "apptainer"} and _methylation_requested(
        config_path, args
    ):
        raise OncoTracerError(
            "the optional methylation branch requires backend host, conda, "
            "or poetry with explicit user-installed Dorado/Modkit/classifier assets; "
            "the stable OncoTracer container does not redistribute those licensed resources"
        )
    if backend in {"host", "poetry", "conda"}:
        if backend in {"conda", "poetry"} and not args.dry_run:
            install = _load_install_config()
            required = {
                "core_prefix",
                "qdnaseq_prefix",
                "ichorcna_prefix",
                "classifier_prefix",
                "gistic_prefix",
            }
            missing = sorted(key for key in required if not install.get(key))
            if missing:
                raise OncoTracerError(
                    f"{backend.capitalize()} backend is not installed; run "
                    f"'oncotracer install --{backend}' "
                    f"(missing: {', '.join(missing)})"
                )
        _preflight_host_runtime(config_path, args)
        _prepare_configured_hg38(config_path, args)
        return _run_host(config_path, args)
    if backend in {"docker"}:
        from .docker_runtime import docker_host_preview, validate_docker_variants, output_runtime_identity
        selected=load_flat_yaml(config_path)
        validate_docker_variants(selected)
        identity = output_runtime_identity(selected, image=getattr(args, "image", None), backend=backend)
        with docker_host_preview(runtime_identity=identity):
            _prepare_configured_hg38(config_path, args)
            outdir = _run_host(config_path, args) if args.dry_run else None
        _run_docker(config_path, args)
        return outdir
    if backend in {"singularity", "apptainer"}:
        _prepare_configured_hg38(config_path, args)
        outdir = _run_host(config_path, args) if args.dry_run else None
        _run_singularity(config_path, args)
        return outdir
    raise OncoTracerError(
        f"unsupported backend {backend!r}; choose host, conda, docker, singularity, or poetry"
    )


def command_run(args: argparse.Namespace) -> int:
    parallel = getattr(args, "parallel_samples", None)
    if parallel is not None:
        parallel_value(parallel)
    outdir = execute_run(Path(args.config), args)
    if args.dry_run:
        target = (
            outdir if outdir is not None else Path(args.config).expanduser().resolve()
        )
        print(f"OncoTracer dry-run validation completed without analysis: {target}")
    elif outdir is not None:
        print(f"OncoTracer native analysis completed: {outdir}")
    return 0


def command_auto(args: argparse.Namespace) -> int:
    from .batch_setup import prepare_auto_command

    root = runtime_root(args.root)
    script = require_file(
        root / "bin" / "scripts" / "generate_auto_params.sh", "Automatic Setup script"
    )
    command = ["bash", script, *prepare_auto_command(args)]
    _run(command, cwd=root, dry_run=args.dry_run, log_command=args.dry_run)
    return 0


QS1_FILES = (
    (
        "https://ftp.sra.ebi.ac.uk/vol1/fastq/ERR123/027/ERR12341627/ERR12341627_1.fastq.gz",
        "public/illumina_ERR12341627/ERR12341627_1.fastq.gz",
        105996523,
        "4c96d551152694b3893ea98b7781a3ae",
    ),
    (
        "https://ftp.sra.ebi.ac.uk/vol1/fastq/ERR123/027/ERR12341627/ERR12341627_2.fastq.gz",
        "public/illumina_ERR12341627/ERR12341627_2.fastq.gz",
        23748473,
        "1b20d9eb98f755244f6383ea1354bd40",
    ),
    (
        "https://ftp.sra.ebi.ac.uk/vol1/fastq/DRR165/DRR165691/DRR165691_1.fastq.gz",
        "public/ont_DRR165691/fastq_pass/barcode01/DRR165691_1.fastq.gz",
        101734666,
        "55a3984cb0334aa4cb0a38255cb71c06",
    ),
)


def prepare_quickstart1(root_path: Path, *, dry_run: bool = False) -> tuple[Path, Path]:
    from .runtime import render_flat_yaml

    root_path = root_path.expanduser().resolve()
    configs = root_path / "configs"
    illumina_config = configs / "illumina.quickstart.yml"
    ont_config = configs / "ont.quickstart.yml"
    if dry_run:
        for url, relative, size, md5 in QS1_FILES:
            print(
                f"Would download and validate {url} -> {root_path / relative} "
                f"(bytes={size}, md5={md5})",
                file=sys.stderr,
            )
        print(f"Would write {illumina_config}", file=sys.stderr)
        print(f"Would write {ont_config}", file=sys.stderr)
        return illumina_config, ont_config

    for url, relative, size, md5 in QS1_FILES:
        download(url, root_path / relative, expected_bytes=size, expected_md5=md5)
    illumina_dir = root_path / "public" / "illumina_ERR12341627"
    sheet = illumina_dir / "illumina.samplesheet.csv"
    with sheet.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["sample", "fastq_1", "fastq_2", "status"])
        writer.writerow(
            [
                "ERR12341627",
                illumina_dir / "ERR12341627_1.fastq.gz",
                illumina_dir / "ERR12341627_2.fastq.gz",
                "tumor",
            ]
        )
    configs.mkdir(parents=True, exist_ok=True)
    atomic_write_text(
        illumina_config,
        render_flat_yaml(
            {
                "mode": "illumina",
                "lpwgs_root": root_path,
                "outdir": root_path / "runs" / "illumina",
                "illumina_samplesheet": sheet,
                "illumina_analysis_type": "solid_biopsy",
                "illumina_caller": "qdnaseq",
                "illumina_binsize_kb": 100,
                "run_cna_classifier": False,
                "force": False,
            }
        ),
    )
    atomic_write_text(
        ont_config,
        render_flat_yaml(
            {
                "mode": "ont",
                "lpwgs_root": root_path,
                "outdir": root_path / "runs" / "ont",
                "ont_folder": root_path / "public" / "ont_DRR165691" / "fastq_pass",
                "ont_barcodes": "barcode01",
                "ont_sample_names": "DRR165691",
                "ont_analysis_type": "liquid_biopsy",
                "ont_caller": "ichorcna",
                "ont_binsize_kb": 500,
                "ont_min_age_minutes": 0,
                "run_cna_classifier": False,
                "force": False,
            }
        ),
    )
    return illumina_config, ont_config


def prepare_quickstart2(root: Path, test_root: Path, *, dry_run: bool = False) -> Path:
    manifest = require_file(
        root / "examples" / "hcc1143_lpwgs" / "manifest.tsv", "HCC1143 manifest"
    )
    reads = test_root / "public" / "hcc1143_lpwgs"
    samples = reads / "samples.csv"
    config_dir = test_root / "configs" / "hcc1143_lpwgs"
    outdir = test_root / "runs" / "hcc1143_lpwgs"
    if not dry_run:
        reads.mkdir(parents=True, exist_ok=True)
    with manifest.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle, delimiter="\t"):
            if dry_run:
                print(
                    f"Would download and validate {row['url']} -> {reads / row['filename']}",
                    file=sys.stderr,
                )
            else:
                download(
                    row["url"],
                    reads / row["filename"],
                    expected_bytes=int(row["bytes"]),
                    expected_md5=row["md5"],
                )
    if dry_run:
        print(f"Would write {samples}", file=sys.stderr)
    else:
        with samples.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["sample_name", "status"])
            for sample in ("HCC1143_DMSO", "HCC1143_BEZ235", "HCC1143_TRAMETINIB"):
                writer.writerow([sample, "TUMOR"])
    script = require_file(
        root / "bin" / "scripts" / "generate_auto_params.sh", "Automatic Setup script"
    )
    _run(
        [
            "bash",
            script,
            "--mode",
            "illumina",
            "--reads-folder",
            reads,
            "--sample-table",
            samples,
            "--config-dir",
            config_dir,
            "--outdir",
            outdir,
        ],
        cwd=root,
        dry_run=dry_run,
    )
    return config_dir / "illumina.auto.yml"


def command_quickstart(args: argparse.Namespace) -> int:
    root = runtime_root(args.root)
    test_root = Path(args.test_root).expanduser().resolve()
    if args.number == "1":
        illumina, ont = prepare_quickstart1(test_root, dry_run=args.dry_run)
        configs = (illumina, ont)
    else:
        configs = (prepare_quickstart2(root, test_root, dry_run=args.dry_run),)

    if args.dry_run:
        if not args.download_only:
            backend = _backend_from(args)
            for config in configs:
                print(
                    f"Would run oncotracer with backend={backend} and config={config}",
                    file=sys.stderr,
                )
        print(
            f"QuickStart {args.number} dry-run completed without writing files: {test_root}"
        )
        return 0

    if not args.download_only:
        for config in configs:
            execute_run(config, args)
        if args.number == "1":
            verify = require_file(
                root / "examples" / "quickstart" / "verify_outputs.py",
                "QuickStart verifier",
            )
            _run([sys.executable, verify, "--test-root", test_root], cwd=root)
        else:
            required = [
                test_root
                / "runs"
                / "hcc1143_lpwgs"
                / "06_workflow_summary"
                / "workflow_summary.txt",
                test_root
                / "runs"
                / "hcc1143_lpwgs"
                / "03_cna_codification"
                / "cna_events.tsv",
                test_root
                / "runs"
                / "hcc1143_lpwgs"
                / "04_cna_custom_plots"
                / "cna_per_sample_pages.pdf",
            ]
            for path in required:
                require_file(path, "QuickStart 2 output")
    if args.download_only:
        print(f"QuickStart {args.number} data prepared: {test_root}")
        print("No analysis has run. Inspect these configurations, then run each:")
        for config in configs:
            print(
                shlex.join(
                    [
                        "oncotracer",
                        "run",
                        "--backend",
                        _backend_from(args),
                        "--config",
                        str(config),
                    ]
                )
            )
        print(
            "To run both analyses and verify the example outputs, repeat quickstart without --download-only."
        )
    else:
        print(f"QuickStart {args.number} completed: {test_root}")
    return 0


def _check_process(
    command: Sequence[str | Path],
    *,
    env: dict[str, str] | None = None,
    accepted_returncodes: set[int] | frozenset[int] | None = None,
    required_output: str | None = None,
    validator: Callable[[], None] | None = None,
) -> dict[str, object]:
    argv = [str(item) for item in command]
    if validator is not None:
        validator()
    try:
        completed = subprocess.run(
            argv, text=True, capture_output=True, env=env, check=False
        )
    finally:
        if validator is not None:
            validator()
    output = f"{completed.stdout or ''}{completed.stderr or ''}".strip()
    lines = output.splitlines()
    accepted = set(accepted_returncodes or {0})
    output_matched = (
        required_output is None
        or re.search(required_output, output, flags=re.IGNORECASE | re.MULTILINE)
        is not None
    )
    return {
        "command": shlex.join(argv),
        "returncode": completed.returncode,
        "accepted_returncodes": sorted(accepted),
        "required_output": required_output,
        "output_matched": output_matched,
        "success": completed.returncode in accepted and output_matched,
        "first_line": lines[0] if lines else "",
        "output_excerpt": output[:4000],
    }


def _missing_probe(path: Path | str, reason: str) -> dict[str, object]:
    return {
        "command": str(path),
        "returncode": None,
        "accepted_returncodes": [],
        "required_output": None,
        "output_matched": False,
        "present": False,
        "success": False,
        "first_line": "",
        "output_excerpt": reason,
    }


def _probe_executable(
    prefix: Path,
    name: str,
    arguments: Sequence[str],
    *,
    accepted_returncodes: set[int] | frozenset[int] | None = None,
    required_output: str | None = None,
    env: dict[str, str] | None = None,
    validator: Callable[[], None] | None = None,
) -> dict[str, object]:
    executable = prefix / "bin" / name
    if not executable.is_file() or not os.access(executable, os.X_OK):
        return _missing_probe(executable, f"missing executable: {executable}")
    result = _check_process(
        [executable, *arguments],
        env=env,
        accepted_returncodes=accepted_returncodes,
        required_output=required_output,
        validator=validator,
    )
    result["present"] = True
    return result


def _configured_native_prefixes(install: dict[str, object]) -> dict[str, Path | None]:
    definitions = {
        "core": ("core_prefix", "ONCOTRACER_CORE_PREFIX"),
        "qdnaseq": ("qdnaseq_prefix", "ONCOTRACER_QDNASEQ_PREFIX"),
        "ichorcna": ("ichorcna_prefix", "ONCOTRACER_ICHORCNA_PREFIX"),
        "classifier": ("classifier_prefix", "ONCOTRACER_CLASSIFIER_PREFIX"),
        "gistic": ("gistic_prefix", "ONCOTRACER_GISTIC_PREFIX"),
        "variants": ("variants_prefix", "ONCOTRACER_VARIANTS_PREFIX"),
    }
    prefixes: dict[str, Path | None] = {}
    for group, (config_key, environment_key) in definitions.items():
        if group == "variants" and install.get("backend") in {"conda", "poetry"}:
            # An inherited environment cannot replace the authenticated managed caller.
            value = install.get(config_key)
        else:
            value = os.environ.get(environment_key) or install.get(config_key)
        prefixes[group] = Path(str(value)).expanduser().resolve() if value else None
    return prefixes


def _contained_environment(
    environment: Mapping[str, str],
    containment: Mapping[str, str | None] | None,
) -> dict[str, str]:
    result = dict(environment)
    result["PYTHONDONTWRITEBYTECODE"] = "1"
    for name, value in (containment or {}).items():
        if value is None:
            result.pop(name, None)
        else:
            result[name] = value
    return result


def _prefix_environment(
    prefix: Path,
    *,
    clean_r: bool = False,
    cpu_only: bool = False,
    containment: Mapping[str, str | None] | None = None,
) -> dict[str, str]:
    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["PATH"] = f"{prefix / 'bin'}{os.pathsep}{environment.get('PATH', '')}"
    if clean_r:
        for name in ("R_HOME", "R_LIBS", "R_LIBS_USER", "R_LIBS_SITE"):
            environment.pop(name, None)
    if cpu_only:
        environment["CUDA_VISIBLE_DEVICES"] = ""
        environment["NVIDIA_VISIBLE_DEVICES"] = "void"
    return _contained_environment(environment, containment)


def _probe_core(prefix: Path | None, toolchain: Toolchain, *, names: set[str] | None = None) -> dict[str, object]:
    definitions: dict[str, tuple[list[str], frozenset[int], str]] = {
        "bwa": ([], frozenset({1}), r"Program:\s*bwa"),
        "samtools": (["--version"], frozenset({0}), r"\bsamtools\b"),
        "minimap2": (["--version"], frozenset({0}), r"(minimap2|^[0-9]+\.[0-9]+)"),
        "pigz": (["--version"], frozenset({0}), r"\bpigz\b"),
        "picard": (["-h"], frozenset({1}), r"(Picard|USAGE|CommandLineProgram)"),
    }
    probes: dict[str, dict[str, object]] = {}
    containment = toolchain.environment("core")
    for name, (arguments, accepted, expected) in definitions.items():
        if names is not None and name not in names:
            continue
        if prefix is not None:
            result = _probe_executable(
                prefix,
                name,
                arguments,
                accepted_returncodes=accepted,
                required_output=expected,
                env=_prefix_environment(prefix, containment=containment),
                validator=toolchain.validate_environment,
            )
        else:
            executable = shutil.which(name)
            if executable:
                result = _check_process(
                    [executable, *arguments],
                    accepted_returncodes=accepted,
                    required_output=expected,
                    env=_contained_environment(os.environ, containment),
                    validator=toolchain.validate_environment,
                )
                result["present"] = True
            else:
                result = _missing_probe(name, f"{name} was not found on PATH")
        probes[name] = result
    return {
        "success": all(bool(probe["success"]) for probe in probes.values()),
        "probes": probes,
    }


def _probe_native_prefixes(
    prefixes: dict[str, Path | None], toolchain: Toolchain
) -> dict[str, dict[str, object]]:
    results: dict[str, dict[str, object]] = {}
    core = prefixes["core"]
    results["core"] = (
        _probe_core(core, toolchain)
        if core is not None
        else {"success": False, "probes": {}, "error": "core prefix is not configured"}
    )

    qdnaseq = prefixes["qdnaseq"]
    if qdnaseq is None:
        results["qdnaseq"] = {
            "success": False,
            "probes": {},
            "error": "qdnaseq prefix is not configured",
        }
    else:
        r_probe = _probe_executable(
            qdnaseq,
            "Rscript",
            [
                "--vanilla",
                "-e",
                'suppressPackageStartupMessages(library(Biobase)); suppressPackageStartupMessages(library(QDNAseq)); cat("QDNASEQ_OK\\n")',
            ],
            required_output=r"QDNASEQ_OK",
            env=_prefix_environment(
                qdnaseq,
                clean_r=True,
                containment=toolchain.environment("qdnaseq"),
            ),
            validator=toolchain.validate_environment,
        )
        results["qdnaseq"] = {
            "success": bool(r_probe["success"]),
            "probes": {"Rscript": r_probe},
        }

    ichorcna = prefixes["ichorcna"]
    if ichorcna is None:
        results["ichorcna"] = {
            "success": False,
            "probes": {},
            "error": "ichorcna prefix is not configured",
        }
    else:
        ichor_r = _probe_executable(
            ichorcna,
            "Rscript",
            [
                "--vanilla",
                "-e",
                'suppressPackageStartupMessages(library(ichorCNA)); cat("ICHORCNA_OK\\n")',
            ],
            required_output=r"ICHORCNA_OK",
            env=_prefix_environment(
                ichorcna,
                clean_r=True,
                containment=toolchain.environment("ichorcna"),
            ),
            validator=toolchain.validate_environment,
        )
        readcounter = _probe_executable(
            ichorcna,
            "readCounter",
            [],
            accepted_returncodes=frozenset({255}),
            required_output=r"Please specify a BAM file\.\s*Usage:",
            env=_prefix_environment(
                ichorcna, containment=toolchain.environment("ichorcna")
            ),
            validator=toolchain.validate_environment,
        )
        results["ichorcna"] = {
            "success": bool(ichor_r["success"]) and bool(readcounter["success"]),
            "probes": {"Rscript": ichor_r, "readCounter": readcounter},
        }

    classifier = prefixes["classifier"]
    if classifier is None:
        results["classifier"] = {
            "success": False,
            "probes": {},
            "error": "classifier prefix is not configured",
        }
    else:
        imports = (
            "import pandas,openpyxl,numpy,scipy,sklearn,matplotlib,jinja2,requests,"
            "reportlab,pypdf,transformers,torch,safetensors,huggingface_hub; "
            'print("CLASSIFIER_OK")'
        )
        python_probe = _probe_executable(
            classifier,
            "python",
            ["-c", imports],
            required_output=r"CLASSIFIER_OK",
            env=_prefix_environment(
                classifier,
                cpu_only=True,
                containment=toolchain.environment("classifier"),
            ),
            validator=toolchain.validate_environment,
        )
        results["classifier"] = {
            "success": bool(python_probe["success"]),
            "probes": {"python": python_probe},
        }

    gistic = prefixes["gistic"]
    if gistic is None:
        results["gistic"] = {
            "success": False,
            "probes": {},
            "error": "gistic prefix is not configured",
        }
    else:
        try:
            gistic_environment = _prefix_environment(
                gistic, containment=toolchain.environment("gistic")
            )
        except OncoTracerError as error:
            gistic_probe = _missing_probe(gistic / "bin" / "gistic2", str(error))
        else:
            gistic_probe = _probe_executable(
                gistic,
                "gistic2",
                ["-h"],
                accepted_returncodes=frozenset({0}),
                required_output=r"Usage:\s*gp_gistic2_from_seg\b",
                env=gistic_environment,
                validator=toolchain.validate_environment,
            )
        results["gistic"] = {
            "success": bool(gistic_probe["success"]),
            "probes": {"gistic2": gistic_probe},
        }
    variants = prefixes.get("variants")
    if variants is None:
        results["variants"] = {"success": False, "probes": {}, "error": "mandatory variants prefix is not configured; rerun oncotracer install"}
    else:
        from .variant_install_checks import verify_variant_environment
        try:
            results["variants"] = verify_variant_environment(variants)
        except OncoTracerError as error:
            results["variants"] = {"success": False, "probes": {}, "error": str(error)}
    return results


def command_doctor(args: argparse.Namespace) -> int:
    with operation("Checking installed tools", verbose=getattr(args, "verbose", False)) as progress:
        result = _command_doctor(args)
        progress.failed = bool(result)
        return result


def _command_doctor(args: argparse.Namespace) -> int:
    backend = _backend_from(args)
    checks: dict[str, object] = {
        "schema": "oncotracer-doctor-v1",
        "oncotracer_version": __version__,
        "backend": backend,
        "python": sys.version.split()[0],
        "executable": sys.argv[0],
        "nextflow_required": False,
        "checked_at": utc_now(),
    }
    source_success = False
    try:
        provenance = get_provenance()
        source_success = (
            bool(provenance.get("source_commit"))
            and bool(provenance.get("source_sha256"))
            and provenance.get("source_tree_dirty") is False
        )
        checks["source"] = {
            "source_commit": provenance.get("source_commit"),
            "source_sha256": provenance.get("source_sha256"),
            "source_sha256_definition": provenance.get("source_sha256_definition"),
            "source_metadata_origin": provenance.get("source_metadata_origin"),
            "source_tree_dirty": provenance.get("source_tree_dirty"),
            "success": source_success,
        }
    except ProvenanceError as error:
        checks["source"] = {
            "source_commit": None,
            "source_sha256": None,
            "source_metadata_origin": "error",
            "source_tree_dirty": None,
            "success": False,
            "error": str(error),
        }
    success = True
    if backend in {"host", "poetry", "conda"}:
        install = _load_install_config()
        prefixes = _configured_native_prefixes(install)
        any_prefix = any(prefix is not None for prefix in prefixes.values())
        require_matrix = backend in {"poetry", "conda"} or any_prefix
        if require_matrix:
            managed_success = True
            managed_backend = _managed_install_backend(install, backend)
            prefix_checks = {
                group: {
                    "path": str(prefix) if prefix is not None else "",
                    "configured": prefix is not None,
                    "exists": prefix.is_dir() if prefix is not None else False,
                }
                for group, prefix in prefixes.items()
            }
            environments: dict[str, dict[str, object]]
            with tempfile.TemporaryDirectory(
                prefix="oncotracer-doctor-runtime-"
            ) as runtime_name:
                runtime_cache = Path(runtime_name)
                runtime_cache.chmod(0o700)
                toolchain = Toolchain(
                    core_prefix=prefixes["core"],
                    qdnaseq_prefix=prefixes["qdnaseq"],
                    ichorcna_prefix=prefixes["ichorcna"],
                    classifier_prefix=prefixes["classifier"],
                    gistic_prefix=prefixes["gistic"],
                    runtime_cache=runtime_cache,
                )
                if managed_backend is not None:
                    try:
                        require_poetry = managed_backend == "poetry"
                        base = _managed_conda_base(
                            install, require_poetry=require_poetry
                        )
                        with contextlib.ExitStack() as stack:
                            managed = dict(stack.enter_context(managed_conda_runtime_lock(
                                base, require_poetry=require_poetry, semantic=False,
                            )))
                            managed["variants"] = stack.enter_context(managed_variants_runtime_lock(
                                prefixes["variants"], semantic=False,
                            ))
                            for group, prefix in prefixes.items():
                                if (
                                    group in managed
                                    and prefix is not None
                                    and managed[group].resolve() != prefix
                                ):
                                    raise OncoTracerError(
                                        "configured prefix differs from the "
                                        f"authenticated managed child: {group}"
                                    )
                            environments = _probe_native_prefixes(prefixes, toolchain)
                            toolchain.validate_environment()
                            checks["managed_install"] = {
                                "success": True,
                                "backend": managed_backend,
                                "base": str(base),
                                "children": {
                                    name: str(path) for name, path in managed.items()
                                },
                            }
                    except OncoTracerError as error:
                        managed_success = False
                        checks["managed_install"] = {
                            "success": False,
                            "backend": managed_backend,
                            "error": str(error),
                        }
                        environments = {
                            group: {
                                "success": False,
                                "probes": {},
                                "error": "managed runtime authentication failed",
                            }
                            for group in prefixes
                        }
                else:
                    checks["managed_install"] = {
                        "success": True,
                        "required": False,
                        "provisioning": "external",
                    }
                    try:
                        environments = _probe_native_prefixes(prefixes, toolchain)
                        toolchain.validate_environment()
                    except OncoTracerError as error:
                        managed_success = False
                        environments = {
                            group: {
                                "success": False,
                                "probes": {},
                                "error": str(error),
                            }
                            for group in prefixes
                        }
            checks["prefixes"] = prefix_checks
            checks["environments"] = environments
            checks["commands"] = environments["core"].get("probes", {})
            success = all(
                item["configured"] and item["exists"] for item in prefix_checks.values()
            )
            success = success and all(
                bool(item["success"]) for item in environments.values()
            )
            success = success and managed_success
        else:
            try:
                with tempfile.TemporaryDirectory(
                    prefix="oncotracer-doctor-runtime-"
                ) as runtime_name:
                    runtime_cache = Path(runtime_name)
                    runtime_cache.chmod(0o700)
                    toolchain = Toolchain(runtime_cache=runtime_cache)
                    core = _probe_core(None, toolchain)
                    toolchain.validate_environment()
            except OncoTracerError as error:
                core = {"success": False, "probes": {}, "error": str(error)}
            checks["prefixes"] = {}
            checks["environments"] = {"core": core}
            checks["commands"] = core["probes"]
            success = bool(core["success"])
    elif backend in {"docker"}:
        from .container_runtime import image_reference
        docker = require_command(backend)
        image = image_reference(args.image or _load_install_config().get("image"), backend)
        result = _check_process(
            [docker, "run", "--rm",
             image, "doctor", "--backend", "host"]
        )
        checks[backend] = result
        success = bool(result["success"])
    elif backend in {"singularity", "apptainer"}:
        install = _load_install_config()
        executable = str(install.get("singularity_command") or _singularity_command())
        sif = str(install.get("sif") or "")
        checks["runtime"] = executable
        checks["sif"] = sif
        try:
            if not executable or not sif:
                raise OncoTracerError(
                    "managed Singularity runtime and SIF are not configured"
                )
            marker = verify_managed_sif_runtime(
                Path(sif).expanduser().resolve(), executable=executable
            )
            checks["managed_sif"] = {"success": True, "marker": marker}
            success = True
        except OncoTracerError as error:
            checks["managed_sif"] = {"success": False, "error": str(error)}
            success = False
    if getattr(args, 'gpu', False):
        from .gpu_runtime import doctor_gpu
        checks['gpu'] = doctor_gpu(backend, _load_install_config(), image=getattr(args, 'image', None))
        success = success and checks['gpu']['success']
    success = bool(success) and source_success
    checks["success"] = success
    if getattr(args, "json", False):
        print(json.dumps(checks, indent=2, sort_keys=True))
    else:
        print(f"OncoTracer {__version__} — {backend} health check")
        for name in ("source", "managed_install", "managed_sif", "docker", "gpu"):
            if name in checks:
                item = checks[name]
                print(f"  {'OK' if item.get('success') else 'FAIL'}  {name.replace('_', ' ')}")
                if item.get("error"):
                    print(f"        {item['error']}")
        for name, item in checks.get("environments", {}).items():
            print(f"  {'OK' if item['success'] else 'FAIL'}  {name}")
            if item.get("error"):
                print(f"        {item['error']}")
            for tool, probe in item.get("probes", {}).items():
                if not probe.get("success"):
                    message = probe.get("error") or probe.get("output_excerpt") or "command unavailable"
                    print(f"        {tool}: {message}")
        print("Ready to run." if success else "Some checks failed. Run doctor --json for full diagnostics.")
    return 0 if success else 1


def command_provenance(args: argparse.Namespace) -> int:
    if getattr(args, "runtime_identity", False):
        from .output_safety import current_runtime_identity
        print(json.dumps(current_runtime_identity(runtime_root()), sort_keys=True))
        return 0
    try:
        record = get_provenance()
    except ProvenanceError as error:
        raise OncoTracerError(f"could not read build provenance: {error}") from error
    if args.json:
        print(json.dumps(record, indent=2, sort_keys=True))
    else:
        for key in (
            "oncotracer_version",
            "source_commit",
            "source_sha256",
            "source_sha256_definition",
            "source_tree_dirty",
            "binary_sha256",
        ):
            value = record[key]
            print(f"{key}={value if value is not None else 'unavailable'}")
    return 0


def _add_common_run_options(parser: argparse.ArgumentParser) -> None:
    from .cohort_options import add_arguments as add_cohort_arguments
    add_cohort_arguments(parser)
    from .cna_options import add_arguments as add_cna_arguments
    add_cna_arguments(parser)
    from .gpu_runtime import add_wait_argument
    add_wait_argument(parser)
    parser.add_argument(
        "--backend", choices=("host", "conda", "docker", "singularity", "poetry")
    )
    parser.add_argument("--threads", type=int, help="total CPU budget; shared across concurrent GLIMPSE2 samples")
    parser.add_argument("--parallel-samples", type=parallel_argument, help="concurrent samples: auto recommends a fit; dynamic ONT scheduling bounds the requested maximum by CPU/RAM")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--root", help="Repository or extracted payload root")
    parser.add_argument("--image")
    parser.add_argument("--sif")
    parser.add_argument("--methylation-caller", choices=("rockfish", "modkit"), help="CpG method: rockfish (default; raw POD5) or modkit (Dorado MM/ML)")
    parser.add_argument(
        "--methylation",
        action="store_true",
        default=None,
        help="add ONT methylation to copy-number analysis; choose --marlin or --sturgeon",
    )
    classifier = parser.add_mutually_exclusive_group()
    classifier.add_argument(
        "--sturgeon",
        dest="methylation_classifier",
        action="store_const",
        const="sturgeon",
        help="classify CNS-tumor methylation with a licensed Sturgeon install",
    )
    classifier.add_argument(
        "--marlin",
        dest="methylation_classifier",
        action="store_const",
        const="marlin",
        help="classify leukemia methylation with explicit MARLIN resources",
    )
    inputs = parser.add_mutually_exclusive_group()
    inputs.add_argument(
        "--pod5-dir",
        help="directory of raw signal to basecall; requires local Dorado models",
    )
    inputs.add_argument(
        "--modbam",
        help="existing modified-base BAM file or directory; alignment policy is methylation_modbam_alignment",
    )
    parser.add_argument(
        "--methylation-only",
        action="store_true",
        default=None,
        help="run ONT methylation without copy-number analysis",
    )
    device = parser.add_mutually_exclusive_group()
    device.add_argument(
        "--gpu",
        action="store_true",
        default=None,
        help="use reserved GPU memory for supported variant, report and methylation stages",
    )
    device.add_argument(
        "--cpu",
        dest="gpu",
        action="store_false",
        default=None,
        help="use CPU only, overriding gpu_usage and methylation_gpu in YAML",
    )


class CommandArgumentParser(argparse.ArgumentParser):
    """Keep argparse failures, adding scoped help and non-executing suggestions."""

    def parse_args(self, args=None, namespace=None):
        values = list(sys.argv[1:] if args is None else args)
        self._error_context = self
        if values:
            for action in self._actions:
                if isinstance(action, argparse._SubParsersAction) and values[0] in action.choices:
                    self._error_context = action.choices[values[0]]
                    break
        return super().parse_args(values, namespace)

    def error(self, message):
        context = getattr(self, "_error_context", self)
        hints = []
        if message.startswith("unrecognized arguments:"):
            for token in message.split(":", 1)[1].split():
                option = token.split("=", 1)[0]
                if not option.startswith("-"):
                    continue
                matches = difflib.get_close_matches(option, context._option_string_actions, n=1, cutoff=0.7)
                if matches:
                    hint = f"Did you mean '{matches[0]}'?"
                    if hint not in hints:
                        hints.append(hint)
        hints.append(f"For available options, run '{context.prog} --help'.")
        super().error(message + "\n" + "\n".join(hints))


def _unknown_command_message(token: str) -> str:
    parser = build_parser()
    commands = set(parser._option_string_actions)
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            commands.update(action.choices)
    commands.difference_update({"internal-run"})
    commands.update({"interactive", "help"})
    matches = difflib.get_close_matches(token, sorted(commands), n=1, cutoff=0.6)
    kind = "option" if token.startswith("-") else "command"
    lines = [f"Unknown {kind} {token!r}."]
    if matches:
        lines.append(f"Did you mean 'oncotracer {matches[0]}'?")
    lines.extend([
        "Interactive setup: oncotracer --interactive --backend docker",
        "Run a saved project: oncotracer run --config /path/to/project/config/run.yml --backend docker",
        "All commands: oncotracer --help",
        "Command options: oncotracer <command> --help",
    ])
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = CommandArgumentParser(
        prog="oncotracer",
        description="Native LP-WGS CNA and variant analysis.",
        epilog=("Browser setup: oncotracer interactive [--ffpe] [setup options] "
                "(also oncotracer --interactive). Command help: oncotracer help COMMAND. "
                "Continue ONT CpG setup: oncotracer --interactive --cpg-from PROJECT. "
                "Use oncotracer setup --help for project, input, backend and resource options."),
    )
    parser.add_argument("--interactive", action="store_true",
                        help="open browser setup; accepts setup options and starts no analysis")
    parser.add_argument("--ffpe", action="store_true",
                        help="with --interactive, preselect Illumina FFPE variants and FFPErase")
    parser.add_argument("--detect-resources", "--detect_resources", action="store_true",
                        help="show parallel sample jobs × cores per sample suggestions; starts no analysis")
    parser.add_argument(
        "--version", action="version", version=f"OncoTracer {__version__}"
    )
    subparsers = parser.add_subparsers(dest="command")
    add_setup_commands(subparsers)
    from .cohort import register as register_cohort
    register_cohort(subparsers)
    from .launch import add_command as add_launch_command
    add_launch_command(subparsers)
    from .rockfish_setup import add_command as add_rockfish_command
    add_rockfish_command(subparsers)
    add_web_command(subparsers)
    add_results_command(subparsers)
    add_reports_command(subparsers)
    add_paper_report_command(subparsers)
    from .ichor_rescue import add_rescue_command
    add_rescue_command(subparsers)
    add_variants_command(subparsers)
    from .haplotype_command import add_haplotype_command
    add_haplotype_command(subparsers)
    add_system_command(subparsers)
    add_uninstall_command(subparsers)
    add_reference_command(subparsers)
    from .compare_cna import add_command as add_comparison
    add_comparison(subparsers)

    install = subparsers.add_parser("install", help="Prepare one execution backend")
    group = install.add_mutually_exclusive_group(required=True)
    group.add_argument("--docker", action="store_true")
    group.add_argument("--singularity", action="store_true")
    group.add_argument("--poetry", action="store_true")
    group.add_argument("--conda", action="store_true")
    install.add_argument("--prefix")
    install.add_argument("--image")
    install.add_argument("--no-pull", action="store_true", help="use an existing local Docker image; still verify it with doctor")
    install.add_argument("--gpu", action="store_true", help="install and verify compatible optional CUDA runtimes (requires an NVIDIA GPU)")
    install.add_argument("--no-launcher", action="store_true", help="leave ~/.local/bin/oncotracer unchanged; do not publish a user command")
    install.add_argument("--sif")
    install.add_argument("--force", action="store_true")
    install.add_argument("--dry-run", action="store_true")
    install.add_argument("--root")
    install.add_argument("--verbose", action="store_true", help="show package-manager output and exact commands")
    install.add_argument("--json", action="store_true", help="machine-readable installation summary")
    install.add_argument("--log-file", help="write detailed diagnostics to this new file")
    install.set_defaults(func=command_install)

    run = subparsers.add_parser("run", help="Run a native analysis from YAML")
    run.add_argument("--config", required=True)
    _add_common_run_options(run)
    run.set_defaults(func=command_run)

    internal = subparsers.add_parser("internal-run", help=argparse.SUPPRESS)
    internal.add_argument("--config", required=True)
    _add_common_run_options(internal)
    internal.set_defaults(func=command_run)

    from .batch_setup import add_auto_arguments

    auto = subparsers.add_parser("auto", help="Create a batch configuration without starting analysis")
    add_auto_arguments(auto)
    auto.set_defaults(func=command_auto)

    quickstart = subparsers.add_parser(
        "quickstart", help="Run a complete public validation example"
    )
    quickstart.add_argument("number", choices=("1", "2"))
    quickstart.add_argument("--test-root", required=True)
    quickstart.add_argument("--download-only", action="store_true")
    _add_common_run_options(quickstart)
    quickstart.set_defaults(func=command_quickstart)

    doctor = subparsers.add_parser("doctor", help="Verify the selected backend")
    doctor.add_argument(
        "--backend", choices=("host", "conda", "docker", "singularity", "poetry")
    )
    doctor.add_argument("--image")
    doctor.add_argument("--gpu", action="store_true", help="also verify real CUDA computation and the reserved GPU runtimes")
    doctor.add_argument("--json", action="store_true", help="complete machine-readable health report")
    doctor.add_argument("--verbose", action="store_true", help="show detailed tool checks")
    doctor.set_defaults(func=command_doctor)

    provenance = subparsers.add_parser(
        "provenance", help="Report exact source and binary provenance"
    )
    provenance_format = provenance.add_mutually_exclusive_group()
    provenance_format.add_argument(
        "--json", action="store_true", help="Emit the complete JSON record"
    )
    provenance_format.add_argument(
        "--runtime-identity", action="store_true",
        help="Emit the exact runtime identity used to validate existing outputs"
    )
    provenance.set_defaults(func=command_provenance)
    return parser


def _legacy_to_modern(values: list[str]) -> list[str]:
    """Translate v1 launcher syntax while keeping execution native."""
    unknown_token = values[0] if values else ""
    if values and values[0] in {"--paper_report", "--paper-report"}:
        return ["paper-report", *values[1:]]
    if (
        not values
        or values[0]
        in {
            "install",
            "run",
            "internal-run",
            "auto",
            "quickstart",
            "doctor",
            "provenance",
            "setup",
            "cohort",
            "web",
            "results",
            "reports",
            "paper-report",
            "rescue-cna",
            "compare-cna",
            "variants",
            "haplotype-evidence",
            "check",
            "system",
            "uninstall",
            "reference",
            "prepare-rockfish",
            "launch",
        }
        or values[0] in {"-h", "--help", "--version"}
    ):
        return values
    if "--uninstall" in values:
        values.remove("--uninstall")
        return ["uninstall", *values]
    backend = None
    for flag, name in (
        ("--docker", "docker"),
        ("--singularity", "singularity"),
        ("--conda", "conda"),
    ):
        if flag in values:
            values.remove(flag)
            backend = name
    if "-params-file" in values:
        index = values.index("-params-file")
        if index + 1 >= len(values):
            raise OncoTracerError("-params-file requires a YAML path")
        config = values[index + 1]
        del values[index : index + 2]
        translated = ["run", "--config", config]
        if backend:
            translated.extend(["--backend", backend])
        if "-resume" in values:
            values.remove("-resume")
        if values:
            raise OncoTracerError(f"unsupported legacy arguments: {shlex.join(values)}")
        return translated
    if "--auto_params" in values:
        values.remove("--auto_params")
        mapping = {
            "--reads_folder": "--reads-folder",
            "--sample_table": "--sample-table",
            "--auto_config_dir": "--config-dir",
            "--auto_outdir": "--outdir",
        }
        return ["auto", *[mapping.get(value, value) for value in values]]
    raise OncoTracerError(_unknown_command_message(unknown_token))


def parse_arguments(values: Sequence[str], parser: argparse.ArgumentParser | None = None) -> argparse.Namespace:
    """Resolve the public browser alias without weakening setup/run boundaries."""
    parser = parser or build_parser()
    values = list(values)
    if values and values[0] == "help":
        values = [*values[1:], "--help"]
    if values and values[0] == "interactive":
        values = ["--interactive", *values[1:]]
    top_level = bool(values) and values[0].startswith("-")
    detection = {"--detect-resources", "--detect_resources"}
    if top_level and detection.intersection(values):
        if "--interactive" in values or "--ffpe" in values:
            raise OncoTracerError("Resource detection is read-only; run --detect-resources separately before --interactive")
        values = ["system", *(value for value in values if value not in detection)]
        top_level = False
    interactive = top_level and "--interactive" in values
    ffpe = top_level and "--ffpe" in values
    if ffpe and not interactive:
        raise OncoTracerError("--ffpe is a browser setup preset; use --interactive --ffpe")
    if interactive:
        values = ["setup", *(value for value in values if value not in {"--interactive", "--ffpe"})]
    args = parser.parse_args(_legacy_to_modern(values))
    if interactive:
        args.interactive = True
        args.ffpe = ffpe
        disallowed = ("run", "terminal", "manual", "non_interactive", "samplesheet",
                      "fastq_1", "fastq_2", "sample_name", "barcodes", "sample_names", "status")
        selected = ["--" + name.replace("_", "-") for name in disallowed if getattr(args, name, None)]
        if selected:
            raise OncoTracerError(
                "--interactive opens browser setup without starting analysis; omit " + ", ".join(selected)
            )
        if args.threads is not None and args.threads < 1:
            raise OncoTracerError("--threads must be positive")
        if ffpe:
            if args.variant_config:
                raise OncoTracerError("--ffpe presets a new FASTQ setup; omit --variant-config and review existing configurations separately")
            if args.backend == "singularity":
                raise OncoTracerError("--ffpe enables variants; the integrated Singularity backend supports CNA only. Choose conda or docker")
            defaults = {"mode": "illumina", "analysis": "cna", "variant_engine": "glimpse2",
                        "variant_specimen_type": "ffpe", "variant_ffperase": "required"}
            for name, value in defaults.items():
                current = getattr(args, name, None)
                if current not in (None, value):
                    raise OncoTracerError(f"--ffpe conflicts with --{name.replace('_', '-')} {current}")
                setattr(args, name, value)
            if args.reads_folder or args.modbam or args.pod5_dir:
                raise OncoTracerError("--ffpe selects Illumina FASTQ setup; use --input-folder for its reads")
            args.variants = True
    return args


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    try:
        values = list(sys.argv[1:] if argv is None else argv)
        if not values:
            parser.print_help()
            return 0
        args = parse_arguments(values, parser)
        if not hasattr(args, "func"):
            parser.print_help()
            return 2
        with isolated_payload_cache(
            bool(getattr(args, "dry_run", False)) or args.command in {"check", "system"}
        ):
            return int(args.func(args))
    except OncoTracerPartialFailure as outcome:
        if not getattr(outcome, "terminal_reported", False):
            print(f"Analysis incomplete. {outcome}", file=sys.stderr)
            print(f"Completed outputs are preserved: {outcome.outdir}", file=sys.stderr)
            print(f"Results: {outcome.outdir / 'index.html'}", file=sys.stderr)
        return 2
    except OncoTracerError as error:
        if not getattr(error, "terminal_reported", False):
            print(f"ERROR: {error}", file=sys.stderr)
        return 2
    except OSError as error:
        if not getattr(error, "terminal_reported", False):
            print(f"ERROR: could not access a required file, directory or command: {error}", file=sys.stderr)
        return 2
    except KeyboardInterrupt as error:
        if not getattr(error, "terminal_reported", False):
            print("Analysis interrupted; completed outputs are retained.", file=sys.stderr)
        if not getattr(error, "terminal_reported", False) and getattr(locals().get("args"), "command", None) in {"run", "internal-run", "variants"}:
            print("Sample completion counts were not finalized. Retained stages will be checked on resume.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
