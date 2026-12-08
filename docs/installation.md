# Install OncoTracer

OncoTracer 6.3.1 runs on 64-bit Linux (x86-64) with Python 3.10–3.13. Install the Python command on the host. Docker supplies the analysis programs.

## Requirements

- Install [Docker Engine](https://docs.docker.com/engine/install/) and run `docker info` as the account that will run OncoTracer.
- Allow at least 120 GiB of free disk for the full Docker setup and initial reference files. Reserve additional space for reads, alignments, results and any imputation panels.
- For a small copy-number analysis, plan for 16 GiB of available memory for Illumina or 24 GiB for Nanopore. A full Illumina analysis budgets at least 32 GiB per simultaneous sample. Large datasets and raw-signal processing need more memory.
- The first run downloads the image and references. Later runs can reuse the same cache. For GPU processing, configure [NVIDIA container support](gpu.md).

## Install version 6.3.1

```bash
python3 -m venv oncotracer-env
source oncotracer-env/bin/activate
python -m pip install "https://github.com/cfarkas/oncotracer/releases/download/v6.3.1/oncotracer-6.3.1-py3-none-any.whl"
oncotracer --version
```

The last command should report `6.3.1`. No Git checkout is needed. The wheel above selects the documented release. A plain `pip install oncotracer` uses the separate PyPI release. Activate the same environment when you open a new terminal.

## Open the browser setup

```bash
oncotracer --interactive --backend docker
```

Open the address printed in the terminal. If setup requests an image, select **Install and verify**. Continue with [your first run](first_run.md) or use [a sample table](launch.md) from the terminal.

To check memory and free disk before running, replace the path below with your project directory:

```bash
oncotracer system --path /absolute/path/to/my-study
```

OncoTracer can download the human reference genome or use a compatible [prepared reference](reference_indexes.md).

## Use Conda instead of Docker

Install [Miniforge](https://github.com/conda-forge/miniforge), then prepare and check the analysis programs:

```bash
oncotracer install --conda
oncotracer doctor --backend conda
oncotracer --interactive --backend conda
```

See [other installation options](installation_details.md) for Apptainer on a computing cluster.

## Upgrade the launcher

In the Python environment where you installed OncoTracer, run:

```bash
python -m pip install --upgrade "https://github.com/cfarkas/oncotracer/releases/download/v6.3.1/oncotracer-6.3.1-py3-none-any.whl"
oncotracer --version
```

Save your settings and restart the browser setup to use the new launcher. Keep the recorded software version when resuming a previous analysis. See [uninstall](uninstall.md) to remove the application or its tools.
