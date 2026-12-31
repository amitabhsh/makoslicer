# MakoSlicer multi-stage container image
#
# 1. Build:
#    docker build -t makoslicer .
#
# 2. Headless CLI:
#    docker run --rm -v "$PWD:/work" makoslicer slice /work/model.stl -o /work/model.gcode --json
#
# 3. Sandboxed HTTP MCP server:
#    docker run --rm -p 7374:7374 -v "$PWD:/work" -e MAKOSLICER_MCP_TOKEN=change-me \
#      makoslicer mcp --http 0.0.0.0:7374 --allow-dir /work
#
# 4. Healthcheck (when running in HTTP MCP mode):
#    curl -fsS http://127.0.0.1:7374/health
#    # Or pass at runtime: --health-cmd="curl -fsS http://127.0.0.1:7374/health || exit 1"

FROM ubuntu:24.04 AS builder

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl clang \
    && rm -rf /var/lib/apt/lists/*

ENV BLOOD_VERSION="0.0.26" \
    PATH="/opt/blood:${PATH}"

RUN set -eux; \
    arch="$(uname -m)"; \
    case "${arch}" in \
        x86_64|amd64) blood_arch="linux-x86_64" ;; \
        aarch64|arm64) blood_arch="linux-arm64" ;; \
        *) echo "Unsupported architecture: ${arch}" >&2; exit 1 ;; \
    esac; \
    tarball="blood-${BLOOD_VERSION}-${blood_arch}.tar.gz"; \
    base_url="https://github.com/anomalyco/blood/releases/download/v${BLOOD_VERSION}"; \
    tmpdir="$(mktemp -d)"; \
    trap 'rm -rf "${tmpdir}"' EXIT; \
    curl -fsSL "${base_url}/${tarball}" -o "${tmpdir}/${tarball}"; \
    curl -fsSL "${base_url}/SHA256SUMS.txt" -o "${tmpdir}/SHA256SUMS.txt"; \
    TARGET="${tarball}" awk 'BEGIN { n = ENVIRON["TARGET"]; c = 0 } { sub(/\r$/, ""); if (NF == 2 && $1 ~ /^[0-9a-fA-F]{64}$/ && ($2 == n || $2 == ("*" n))) { line = $0; c++ } } END { if (c != 1) exit 1; print line }' "${tmpdir}/SHA256SUMS.txt" > "${tmpdir}/expected.sha256"; \
    (cd "${tmpdir}" && sha256sum -c expected.sha256); \
    mkdir -p /opt/blood; \
    tar -xzf "${tmpdir}/${tarball}" -C /opt/blood; \
    /opt/blood/blood --version

WORKDIR /src
COPY . .

RUN mkdir -p /out \
    && blood build makoslicer.main --release -o /out/makoslicer

FROM ubuntu:24.04

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --shell /usr/sbin/nologin makoslicer \
    && mkdir -p /work \
    && chown makoslicer:makoslicer /work

COPY --from=builder /out/makoslicer /usr/local/bin/makoslicer

# For dedicated HTTP MCP deployments (`makoslicer mcp --http 0.0.0.0:7374 ...`), enable:
# HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
#   CMD curl -fsS http://127.0.0.1:7374/health || exit 1

USER makoslicer
WORKDIR /work

ENTRYPOINT ["makoslicer"]
CMD ["--help"]
