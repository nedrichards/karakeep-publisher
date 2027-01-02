# SPDX-License-Identifier: GPL-3.0-only
FROM docker.io/library/python:3.15-slim-trixie@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a AS base

FROM base AS builder
WORKDIR /build
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_CACHE_DIR=1
COPY uv.lock ./
COPY scripts/bootstrap_uv.py ./bootstrap_uv.py
RUN python bootstrap_uv.py > /tmp/uv.txt \
 && python -m pip install --require-hashes --only-binary=:all: -r /tmp/uv.txt
COPY pyproject.toml ./
RUN uv export --locked --only-group build --no-emit-project --no-header --quiet -o /tmp/build.txt \
 && python -m pip install --require-hashes --only-binary=:all: -r /tmp/build.txt \
 && uv export --locked --no-dev --no-emit-project --no-header --quiet -o requirements.txt \
 && python -m pip download --require-hashes --only-binary=:all: -d /wheelhouse -r requirements.txt
COPY LICENSE THIRD-PARTY-NOTICES.md ./
COPY src/ src/
COPY scripts/check_debian.py ./
RUN python -m pip wheel --no-index --no-deps --no-build-isolation -w /wheelhouse . \
 && cp requirements.txt /wheelhouse/

FROM base
ARG VERSION=1.2.0
ARG REVISION=local
LABEL org.opencontainers.image.source="https://github.com/nedrichards/karakeep-publisher" \
      org.opencontainers.image.licenses="GPL-3.0-only" \
      org.opencontainers.image.description="Publish static bookmark feeds from Karakeep" \
      org.opencontainers.image.version="${VERSION}" \
      org.opencontainers.image.revision="${REVISION}"
RUN --mount=type=bind,from=builder,source=/build/check_debian.py,target=/check_debian.py \
    apt-get -o APT::Update::Error-Mode=any -o Acquire::Retries=3 -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30 update \
 && apt-get dist-upgrade -y --no-install-recommends \
 && apt-get install -y --no-install-recommends ca-certificates openssh-client rsync \
 && python /check_debian.py \
 && rm -rf /var/lib/apt/lists/* \
 && groupadd -g 10001 publisher \
 && useradd --uid 10001 --gid publisher --no-create-home --home-dir /tmp --shell /usr/sbin/nologin publisher \
 && install -d -m 0700 -o publisher -g publisher /data /secrets /config
RUN --mount=type=bind,from=builder,source=/wheelhouse,target=/wheelhouse \
    python -m pip install --no-index --no-cache-dir --find-links=/wheelhouse --require-hashes -r /wheelhouse/requirements.txt \
 && python -m pip install --no-cache-dir --no-index --no-deps /wheelhouse/karakeep_publisher-*.whl \
 && python -m pip check \
 && python -m pip uninstall --yes pip \
 && python -c "import ensurepip, pathlib, shutil; shutil.rmtree(pathlib.Path(ensurepip.__file__).parent / '_bundled')"
ENV HOME=/tmp TZ=UTC PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 10001:10001
ENTRYPOINT ["karakeep-publisher"]
CMD ["--config", "/config/config.toml", "run"]
HEALTHCHECK --interval=60s --timeout=10s --start-period=120s --retries=3 CMD ["karakeep-publisher", "--config", "/config/config.toml", "health"]
