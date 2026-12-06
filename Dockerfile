# syntax=docker/dockerfile:1
# CPU image by default. For CUDA:
#   docker build --build-arg EXTRAS=cuda -t whisper-hub:cuda .
#
# Dependencies are installed from uv.lock -- the same lock CI installs with
# `uv sync --locked` -- so the image runs the versions the tests were run against
# instead of whatever the loose ranges in pyproject.toml resolve to that day.
# The build is split so that the dependency layer only depends on pyproject.toml and
# uv.lock: editing application source reuses it instead of re-resolving the
# environment (and re-downloading ~1.5-2 GB of nvidia wheels for EXTRAS=cuda).

FROM python:3.12-slim AS builder

# Pinned uv; it is only needed while building and never reaches the runtime image.
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /uvx /bin/

ARG EXTRAS=""

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

# Dependency layer. Only the lock and the project metadata are needed to install
# the environment; no application source is copied yet.
COPY pyproject.toml uv.lock README.md LICENSE ./
RUN --mount=type=cache,target=/root/.cache/uv,sharing=locked \
    set -eu; \
    if [ -n "$EXTRAS" ]; then \
        uv sync --frozen --no-dev --no-install-project --extra "$EXTRAS"; \
    else \
        uv sync --frozen --no-dev --no-install-project; \
    fi

# Application layer: source, then the project itself (its console script) on top of
# the already-installed environment.
COPY whisper_hub ./whisper_hub
RUN --mount=type=cache,target=/root/.cache/uv,sharing=locked \
    set -eu; \
    if [ -n "$EXTRAS" ]; then \
        uv sync --frozen --no-dev --extra "$EXTRAS"; \
    else \
        uv sync --frozen --no-dev; \
    fi

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    WHUB_HOST=0.0.0.0 \
    WHUB_PORT=8765 \
    WHUB_DATA_DIR=/data \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

# Copy the finished environment and source; uv stays behind in the builder stage.
COPY --from=builder /app/.venv /app/.venv
COPY --from=builder /app/whisper_hub /app/whisper_hub

# Run unprivileged; /data and the model cache belong to the app user.
RUN useradd --create-home --uid 1000 app \
    && mkdir -p /data /home/app/.cache/huggingface \
    && chown -R app:app /data /home/app/.cache \
    && chmod 700 /data
USER app
ENV HOME=/home/app
VOLUME ["/data"]

EXPOSE 8765

# /readyz is a readiness probe (200 only once setup is finished and a model is loaded);
# /healthz would always be 200 and hide a hub that cannot transcribe. A fresh install
# therefore reports unhealthy until the wizard is completed -- intended, and harmless
# because `restart: unless-stopped` ignores health status. start_period only covers
# process start-up before the port is bound: a first model download takes minutes, so
# it cannot be covered by a fixed grace period and is not pretended to be.
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/readyz' % os.environ.get('WHUB_PORT', '8765'), timeout=4)" || exit 1

CMD ["whisper-hub"]
