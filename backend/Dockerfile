# ============================================================
# Stage 1: builder — install build tools and compile deps
# ============================================================
# The base image is pinned by version and digest; Dependabot proposes updates.
FROM python:3.12.16-slim@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b AS builder

WORKDIR /build

# Build-time system dependencies (gcc for source builds, git for the git+https://
# dependencies of the lock)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev \
    libgeos-dev \
    libproj-dev \
    libgdal-dev \
    gcc \
    g++ \
    make \
    git \
    libsqlite3-dev \
    zlib1g-dev \
    && rm -rf /var/lib/apt/lists/*

# Build tippecanoe (MVT tile generator), pinned by the commit of its version, since a tag
# can move
RUN git clone --depth 1 --branch 2.79.0 https://github.com/felt/tippecanoe.git /tmp/tippecanoe && \
    cd /tmp/tippecanoe && \
    test "$(git rev-parse HEAD)" = 68ab8dcc229f95b8b25877697d5e8d66783af503 && \
    make -j$(nproc) && make install && \
    rm -rf /tmp/tippecanoe

# uv installs the locked environment (DEV-6.2, DEV-6.3), pinned by version and digest.
COPY --from=ghcr.io/astral-sh/uv:0.13.0@sha256:cdc6093146eb3ff6a40107b38f008b789e050e77ad87865e381d9917da55a168 /uv /usr/local/bin/uv

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

COPY pyproject.toml uv.lock ./

# The application code is copied in the runtime stage, so the project itself is not
# installed. GDAL's Python binding must equal the system library (gdal-config), so
# it is installed after the lock (a deviation of DEV-6.3, listed in CLAUDE.md).
RUN uv sync --locked --no-dev --no-install-project && \
    uv pip install --python /opt/venv/bin/python --no-cache "GDAL==$(gdal-config --version)"

# ============================================================
# Stage 2: runtime — lean production image
# ============================================================
FROM python:3.12.16-slim@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b

WORKDIR /app

# Runtime-only system libraries (no compilers, no git)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    libgeos-c1t64 \
    libproj25 \
    libgdal36 \
    gdal-bin \
    libexpat1 \
    libsqlite3-0 \
    zlib1g \
    postgresql-client \
    && rm -rf /var/lib/apt/lists/*

# Copy tippecanoe binary from builder
COPY --from=builder /usr/local/bin/tippecanoe /usr/local/bin/tippecanoe

# Create non-root user with pinned UID/GID (stable across rebuilds for bind mount ownership)
RUN groupadd -r -g 999 hydro && useradd -r -u 999 -g hydro -d /app -s /sbin/nologin hydro

# Copy pre-built virtualenv from builder
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copy application code
COPY . .

# Ensure entrypoint is executable and set ownership
RUN chmod +x /app/entrypoint.sh && chown -R hydro:hydro /app

USER hydro

EXPOSE 8000

ENTRYPOINT ["/app/entrypoint.sh"]
# uvicorn prints no access line (it would name the client) and nothing below a warning;
# api.main writes the logs of Nogat DEV-12.4 to DEV-12.8. It leaves a proxy's headers to
# the app, which reads them once (api/front.py)
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-proxy-headers", "--no-access-log", "--log-level", "warning"]
