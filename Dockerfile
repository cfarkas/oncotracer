# Pin the tested ONT callers and their original environment/model paths.
# No Docker socket, privileged execution, or nested Singularity is needed.
FROM hkubal/clairs-to:v0.4.4@sha256:4587ee6307575f68eec686f8cce23919a59b20b8f97c6d84d0084b1ef46a8c01 AS ont_callers

# Keep TensorFlow CUDA 12.2 separate from ClairS-TO's CUDA 12.4 PyTorch.
FROM ont_callers AS clair3_gpu
RUN /opt/micromamba/envs/clairs-to/bin/python -m venv --system-site-packages /opt/oncotracer-gpu/clair3 \
    && /opt/oncotracer-gpu/clair3/bin/python -m pip install --no-cache-dir 'tensorflow[and-cuda]==2.15.1'

# CNA uses the native controller; complete short variants use bundled Nextflow.
FROM condaforge/miniforge3:24.11.3-0

SHELL ["/bin/bash", "-o", "pipefail", "-c"]
ENV DEBIAN_FRONTEND=noninteractive \
    ONCOTRACER_HOME=/opt/oncotracer \
    ONCOTRACER_CORE_PREFIX=/opt/conda \
    ONCOTRACER_QDNASEQ_PREFIX=/opt/oncotracer-envs/qdnaseq \
    ONCOTRACER_ICHORCNA_PREFIX=/opt/oncotracer-envs/ichorcna \
    ONCOTRACER_CLASSIFIER_PREFIX=/opt/oncotracer-envs/classifier \
    ONCOTRACER_GISTIC_PREFIX=/opt/oncotracer-envs/gistic \
    ONCOTRACER_VARIANTS_PREFIX=/opt/oncotracer-envs/variants \
    ONCOTRACER_STRELKA_PREFIX=/opt/oncotracer-envs/strelka2 \
    ONCOTRACER_FFPERASE_PREFIX=/opt/oncotracer-envs/ffperase \
    NXF_HOME=/tmp/nextflow \
    NXF_DIST=/opt/nextflow/framework \
    NXF_PLUGINS_DIR=/tmp/nextflow-plugins \
    NXF_VER=26.04.2 \
    NXF_OFFLINE=true \
    NXF_DISABLE_CHECK_LATEST=true \
    MPLBACKEND=Agg \
    PYTHONUNBUFFERED=1 \
    PATH=/opt/conda/bin:/usr/local/bin:$PATH

# Miniforge already provides the bootstrap shell, certificates, Git, curl,
# wget, tar, and gzip. Keeping the image Conda-only avoids dependence on an
# independently changing Ubuntu package mirror during reproducible builds.
WORKDIR ${ONCOTRACER_HOME}
COPY environments/ ${ONCOTRACER_HOME}/environments/

# Core tools retain /opt/conda for native helpers and packaged caller builds.
# Stage the base prefix in this writable layer before Conda replaces packages.
# Updating files directly in Miniforge's lower layer otherwise triggers a copy
# and filesystem sync for each rename, which is costly on disk-backed CI VMs.
RUN cp -a /opt/conda /opt/oncotracer-core-stage \
    && rm -rf /opt/conda \
    && mv /opt/oncotracer-core-stage /opt/conda \
    && conda config --system --set channel_priority strict \
    && conda env update --prefix /opt/conda --file environments/native-core.yml \
    && conda clean -afy

# Keep the pinned launcher and framework readable for arbitrary container UIDs.
# Runtime checks and workflow parsing work offline, without nested containers.
RUN mkdir -p /opt/nextflow/framework/26.04.2 \
    && curl -fsSL --retry 3 https://www.nextflow.io/releases/v26.04.2/nextflow -o /usr/local/bin/nextflow \
    && curl -fsSL --retry 3 https://www.nextflow.io/releases/v26.04.2/nextflow-26.04.2-one.jar -o /opt/nextflow/framework/26.04.2/nextflow-26.04.2-one.jar \
    && chmod 0755 /usr/local/bin/nextflow \
    && chmod -R a+rX /opt/nextflow \
    && NXF_HOME=/tmp/nextflow-build nextflow -version

COPY scripts/bioconductor_mirror.sh /opt/build-support/bioconductor_mirror.sh

# Cache completed environments separately; legacy annotation checksum checks stay.
RUN BASH_ENV=/opt/build-support/bioconductor_mirror.sh conda env create --prefix "${ONCOTRACER_QDNASEQ_PREFIX}" --file environments/native-qdnaseq.yml \
    && conda clean -afy
RUN BASH_ENV=/opt/build-support/bioconductor_mirror.sh conda env create --prefix "${ONCOTRACER_ICHORCNA_PREFIX}" --file environments/native-ichorcna.yml \
    && conda clean -afy
RUN conda env create --prefix "${ONCOTRACER_CLASSIFIER_PREFIX}" --file environments/native-classifier.yml \
    && conda clean -afy
RUN conda env create --prefix "${ONCOTRACER_GISTIC_PREFIX}" --file environments/native-gistic2.yml \
    && conda clean -afy
# Includes pinned QUILT2 + R dependencies; reference panels stay in a mounted cache.
RUN conda env create --prefix "${ONCOTRACER_VARIANTS_PREFIX}" --file environments/native-variants.yml \
    && conda clean -afy
RUN conda env create --prefix "${ONCOTRACER_FFPERASE_PREFIX}" --file environments/native-ffperase.yml \
    && conda clean -afy

RUN conda env create --prefix "${ONCOTRACER_STRELKA_PREFIX}" --file environments/native-strelka2.yml \
    && conda clean -afy

# Preserve upstream absolute prefixes and licenses. Normalize ownership while
# creating each layer: upstream ClairS-TO files include UID 1000088, outside
# standard container user namespace mappings. A later chown cannot repair older layers.
# The isolated wrappers keep ONT libraries out of the core and short-read envs.
COPY --from=ont_callers --chown=0:0 /opt/bin/ /opt/bin/
COPY --from=ont_callers --chown=0:0 /opt/micromamba/ /opt/micromamba/
COPY --from=clair3_gpu --chown=0:0 /opt/oncotracer-gpu/clair3/ /opt/oncotracer-gpu/clair3/
COPY oncotracer_cli/gpu_callers.py /opt/build-support/gpu_callers.py
RUN /opt/conda/bin/python /opt/build-support/gpu_callers.py \
    --clair3-bin /opt/micromamba/envs/clairs-to/bin --clairsto-bin /opt/bin
COPY scripts/docker_run_clairs_to.sh /usr/local/bin/run_clairs_to
COPY scripts/docker_run_clair3.sh /usr/local/bin/run_clair3.sh
RUN chmod 0755 /usr/local/bin/run_clairs_to /usr/local/bin/run_clair3.sh \
    && /usr/local/bin/run_clairs_to --help >/dev/null \
    && /usr/local/bin/run_clair3.sh --help >/dev/null

# A bounded CUDA report runtime also serves Illumina projects. The normal
# classifier environment remains available for CPU analyses.
RUN conda env create --prefix /opt/oncotracer-envs/gpu-reports --file environments/native-gpu-reports.yml \
    && conda clean -afy
ENV ONCOTRACER_GPU_REPORTS_PREFIX=/opt/oncotracer-envs/gpu-reports

ENV ONCOTRACER_CONTAINER_RUNTIME=docker

# Keep classifier dependencies separate from the validated CNA/variant environments.
RUN CONDA_OVERRIDE_CUDA=11.8 conda env create --prefix /opt/oncotracer-envs/marlin --file environments/native-marlin.yml \
    && conda clean -afy
RUN conda env create --prefix /opt/oncotracer-envs/sturgeon-deps --file environments/native-sturgeon-deps.yml \
    && conda clean -afy

# Authenticate the bundled launcher and JAR before publishing the image. Runtime
# preparation copies this read-only distribution into a verified generation.
RUN echo 'a73e0d796932b9455cbef207dda4937b98b06b687b049acda46c152d1d25f2c9  /usr/local/bin/nextflow' | sha256sum -c - \
    && echo 'a0fc1d8cadedd6c8aae0532da04da06a3b642d910bc9a15718ba263ac9013a2b  /opt/nextflow/framework/26.04.2/nextflow-26.04.2-one.jar' | sha256sum -c -

# Large pinned model downloads use bounded parallel connections with resume.
# Keep this small helper separate from the scientific runtime environments.
RUN conda create --yes --prefix /opt/oncotracer-downloader --channel conda-forge aria2=1.37.0 \
    && /opt/oncotracer-downloader/bin/aria2c --version >/dev/null \
    && conda clean -afy

COPY . ${ONCOTRACER_HOME}/

# Isolate Rockfish dependencies from CNA, variant and classifier runtimes.
# Public caller/model only; user-licensed Sturgeon remains an external resource.
RUN CC=/opt/conda/bin/x86_64-conda-linux-gnu-gcc \
    CXX=/opt/conda/bin/x86_64-conda-linux-gnu-g++ \
    /opt/conda/bin/python -B -m oncotracer_cli.cli prepare-rockfish \
    --directory /opt/oncotracer-rockfish --python /opt/conda/bin/python --cuda \
    && chmod 0755 /opt/oncotracer-rockfish/source
ENV ONCOTRACER_ROCKFISH_PREFIX=/opt/oncotracer-rockfish

# MARLIN model: CC-BY-4.0; its MIT adapter and attribution ship with this image.
# Dorado and licensed Sturgeon are prepared only in each user's private cache.
RUN /opt/conda/bin/python -B -c "from oncotracer_cli.managed_resources import prepare_marlin; prepare_marlin('/opt/oncotracer-resources/marlin')" \
    && cp bin/scripts/MARLIN-MIT-LICENSE.txt docs/licenses/MARLIN-model-attribution.txt /opt/oncotracer-resources/marlin/ \
    && RETICULATE_PYTHON=/opt/oncotracer-envs/marlin/bin/python RETICULATE_USE_MANAGED_VENV=no CUDA_VISIBLE_DEVICES=-1 \
       /opt/oncotracer-envs/marlin/bin/Rscript --vanilla bin/scripts/native_marlin_preflight.R --python /opt/oncotracer-envs/marlin/bin/python \
    && /opt/oncotracer-envs/marlin/bin/modkit --version \
    && /opt/oncotracer-envs/sturgeon-deps/bin/python -c "import numpy,pandas,onnxruntime,pysam,modbampy"

# Run the same isolated tool and synthetic-call probes used by Conda installation.
RUN python -B -c "from pathlib import Path; from oncotracer_cli.variant_install_checks import verify_variant_environment; verify_variant_environment(Path('/opt/oncotracer-envs/variants'))"
RUN PATH="${ONCOTRACER_VARIANTS_PREFIX}/bin:/opt/micromamba/envs/clairs-to/bin:${PATH}" /opt/conda/bin/python -B -m unittest tests.test_variant_work tests.test_glimpse_parallel tests.test_glimpse_preflight_parallel tests.test_haplotype_evidence tests.test_variant_postcalling tests.test_quilt2_recovery tests.test_gpu_resources tests.test_glimpse_joint tests.test_glimpse_resume tests.test_optional_cohort tests.test_glimpse_storage tests.test_dynamic_resources tests.test_scheduler_recovery tests.test_quilt_parallel tests.test_gistic_eligibility tests.test_project_resume tests.test_podman_backend tests.test_cna_sensitivity tests.test_broad_cna tests.test_compare_cna -q
RUN "${ONCOTRACER_QDNASEQ_PREFIX}/bin/Rscript" --vanilla tests/test_cna_coverage.R
RUN "${ONCOTRACER_CLASSIFIER_PREFIX}/bin/python" -B -m unittest tests.test_native_classifier.NativeClassifierTests.test_required_gistic_with_one_eligible_sample_finishes_reports_and_preserves_qc -q

# Bind release identity only after runtime/model preparation and checks.
# A merge commit can reuse those layers while producing its own bound binary.
ARG SOURCE_COMMIT
ARG SOURCE_SHA256

LABEL org.opencontainers.image.title="OncoTracer" \
      org.opencontainers.image.version="8.0.0" \
      org.opencontainers.image.description="Native LP-WGS CNA and small-variant analysis" \
      org.opencontainers.image.source="https://github.com/cfarkas/oncotracer" \
      org.opencontainers.image.revision="${SOURCE_COMMIT}" \
      org.opencontainers.image.source.sha256="${SOURCE_SHA256}" \
      org.opencontainers.image.licenses="MIT"

RUN if [[ -z "${SOURCE_COMMIT}" && -z "${SOURCE_SHA256}" ]]; then \
        python scripts/build_native_binary.py \
          --root "${ONCOTRACER_HOME}" --output /usr/local/bin/oncotracer \
          --allow-unbound-development; \
    elif [[ -n "${SOURCE_COMMIT}" && -n "${SOURCE_SHA256}" ]]; then \
        python scripts/build_native_binary.py \
          --root "${ONCOTRACER_HOME}" --output /usr/local/bin/oncotracer \
          --source-commit "${SOURCE_COMMIT}" --source-sha256 "${SOURCE_SHA256}"; \
    else \
        echo "SOURCE_COMMIT and SOURCE_SHA256 must be supplied together" >&2; \
        exit 2; \
    fi \
    && chmod 0755 /usr/local/bin/oncotracer \
    && oncotracer --version \
    && test -s "${ONCOTRACER_HOME}/oncotracer_cli/lpwgs/main.nf" \
    && test -s "${ONCOTRACER_HOME}/oncotracer_cli/lpwgs/bin/bcftools_compat.py" \
    && NXF_HOME=/tmp/nextflow-build nextflow -version

ENTRYPOINT ["oncotracer"]
CMD ["--help"]
