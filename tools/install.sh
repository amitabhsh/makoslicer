#!/bin/sh
set -eu

VERSION="0.2.0"
DIR="${HOME}/.local/bin"
REPO="amitabhsh/makoslicer"
DRY_RUN=0

usage() {
    cat <<EOF
Usage: install.sh [OPTIONS]

Install the MakoSlicer binary from GitHub Releases and verify its SHA-256 checksum.

Options:
  --version VER     Release version to install (default: ${VERSION})
  --dir DIR         Target installation directory (default: \${HOME}/.local/bin)
  --repo OWNER/REPO GitHub repository slug (default: ${REPO})
  --dry-run         Print detected platform, URLs, install path, and MCP config without network or disk changes
  -h, --help        Show this help message and exit
EOF
}

die() {
    printf 'install.sh: %s\n' "$1" >&2
    exit 1
}

while [ "$#" -gt 0 ]; do
    case "$1" in
        --version)
            [ "$#" -ge 2 ] || die "missing value for --version"
            VERSION="$2"
            shift 2
            ;;
        --version=*)
            VERSION="${1#--version=}"
            shift
            ;;
        --dir)
            [ "$#" -ge 2 ] || die "missing value for --dir"
            DIR="$2"
            shift 2
            ;;
        --dir=*)
            DIR="${1#--dir=}"
            shift
            ;;
        --repo)
            [ "$#" -ge 2 ] || die "missing value for --repo"
            REPO="$2"
            shift 2
            ;;
        --repo=*)
            REPO="${1#--repo=}"
            shift
            ;;
        --dry-run)
            DRY_RUN=1
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            die "unknown option: $1 (try --help)"
            ;;
    esac
done

[ -n "$VERSION" ] || die "--version must not be empty"
[ -n "$DIR" ] || die "--dir must not be empty"
[ -n "$REPO" ] || die "--repo must not be empty"

case "$VERSION" in
    *[!0-9A-Za-z._-]*|*..*)
        die "invalid --version '${VERSION}': must match ^[0-9A-Za-z._-]+$ without '..'"
        ;;
esac

case "$REPO" in
    */*/*|/*|*/|*..*)
        die "invalid --repo '${REPO}': must match ^[0-9A-Za-z._-]+/[0-9A-Za-z._-]+$ without '..'"
        ;;
    */*)
        repo_owner="${REPO%%/*}"
        repo_name="${REPO#*/}"
        case "$repo_owner:$repo_name" in
            :*|*:|*[!0-9A-Za-z._-]*:*)
                die "invalid --repo '${REPO}': must match ^[0-9A-Za-z._-]+/[0-9A-Za-z._-]+$"
                ;;
        esac
        case "$repo_name" in
            *[!0-9A-Za-z._-]*)
                die "invalid --repo '${REPO}': must match ^[0-9A-Za-z._-]+/[0-9A-Za-z._-]+$"
                ;;
        esac
        ;;
    *)
        die "invalid --repo '${REPO}': must match ^[0-9A-Za-z._-]+/[0-9A-Za-z._-]+$"
        ;;
esac

os=$(uname -s)
arch=$(uname -m)

case "${os}:${arch}" in
    Darwin:arm64)
        platform="macos-arm64"
        ;;
    Linux:x86_64|Linux:amd64)
        platform="linux-x86_64"
        ;;
    Linux:aarch64|Linux:arm64)
        platform="linux-arm64"
        ;;
    *)
        die "unsupported platform: ${os} ${arch} (supported: Darwin arm64, Linux x86_64, Linux aarch64/arm64)"
        ;;
esac

archive="makoslicer-${VERSION}-${platform}.tar.gz"
base_url="https://github.com/${REPO}/releases/download/v${VERSION}"
archive_url="${base_url}/${archive}"
checksum_url="${base_url}/SHA256SUMS.txt"
dest="${DIR%/}/makoslicer"

json_escape() {
    STR="$1" awk 'BEGIN {
        s = ENVIRON["STR"]
        n = length(s)
        for (i = 1; i <= n; i++) {
            c = substr(s, i, 1)
            if (c == "\\") printf "\\\\"
            else if (c == "\"") printf "\\\""
            else if (c == "\t") printf "\\t"
            else if (c == "\r") printf "\\r"
            else if (c == "\n") printf "\\n"
            else printf "%s", c
        }
    }'
}

print_mcp_snippets() {
    bin_path="$1"
    json_bin_path=$(json_escape "$bin_path")
    cat <<EOF

MCP registration snippets:

1. Claude Code:
   claude mcp add makoslicer -- "${bin_path}" mcp

2. Codex:
   codex mcp add makoslicer -- "${bin_path}" mcp

3. Claude Desktop (claude_desktop_config.json):
   {
     "mcpServers": {
       "makoslicer": {
         "command": "${json_bin_path}",
         "args": ["mcp"]
       }
     }
   }

4. Cursor (.cursor/mcp.json):
   {
     "mcpServers": {
       "makoslicer": {
         "command": "${json_bin_path}",
         "args": ["mcp"]
       }
     }
   }
EOF
}

if [ "$DRY_RUN" -eq 1 ]; then
    cat <<EOF
Dry run (no network requests or filesystem changes made):
  Platform:     ${platform} (${os} ${arch})
  Archive URL:  ${archive_url}
  Checksum URL: ${checksum_url}
  Install path: ${dest}
EOF
    print_mcp_snippets "$dest"
    exit 0
fi

download() {
    url="$1"
    out="$2"
    if command -v curl >/dev/null 2>&1; then
        curl -fsSL "$url" -o "$out"
    elif command -v wget >/dev/null 2>&1; then
        wget -qO "$out" "$url"
    else
        die "curl or wget is required to download ${url}"
    fi
}

verify_sha256() {
    sum_file="$1"
    target_name="$2"
    work_dir="$3"

    matched_line=$(TARGET_NAME="$target_name" awk '
        BEGIN { name = ENVIRON["TARGET_NAME"]; count = 0 }
        {
            sub(/\r$/, "")
            if (NF == 2 && $1 ~ /^[0-9a-fA-F]{64}$/ && ($2 == name || $2 == ("*" name))) {
                line = $0
                count++
            }
        }
        END {
            if (count != 1) exit 1
            print line
        }
    ' "$sum_file") || die "expected exactly one valid SHA-256 entry for ${target_name} in SHA256SUMS.txt"

    expected_file="${work_dir}/expected.sha256"
    printf '%s\n' "$matched_line" > "$expected_file"

    if command -v sha256sum >/dev/null 2>&1; then
        (cd "$work_dir" && sha256sum -c "expected.sha256")
    elif command -v shasum >/dev/null 2>&1; then
        (cd "$work_dir" && shasum -a 256 -c "expected.sha256")
    else
        die "sha256sum or shasum is required to verify checksums"
    fi
}

workdir=$(mktemp -d)
tmp_dest=""
cleanup() {
    rm -rf "$workdir"
    if [ -n "$tmp_dest" ] && [ -e "$tmp_dest" ]; then
        rm -f "$tmp_dest"
    fi
}
trap cleanup EXIT
trap 'cleanup; exit 130' INT
trap 'cleanup; exit 143' TERM

printf 'Downloading %s...\n' "$archive_url"
download "$archive_url" "${workdir}/${archive}"
download "$checksum_url" "${workdir}/SHA256SUMS.txt"

printf 'Verifying SHA-256 checksum...\n'
verify_sha256 "${workdir}/SHA256SUMS.txt" "$archive" "$workdir"

extract_dir="${workdir}/extract"
mkdir -p "$extract_dir"
tar xzf "${workdir}/${archive}" -C "$extract_dir"

extracted_bin="${extract_dir}/makoslicer-${VERSION}-${platform}/makoslicer"
if [ ! -e "$extracted_bin" ] && [ ! -L "$extracted_bin" ]; then
    extracted_bin="${extract_dir}/makoslicer"
fi
[ -f "$extracted_bin" ] && [ ! -L "$extracted_bin" ] || die "archive did not contain a regular makoslicer binary"

mkdir -p "$DIR"
tmp_dest=$(mktemp "${DIR%/}/.makoslicer.tmp.XXXXXX")
cp "$extracted_bin" "$tmp_dest"
chmod 755 "$tmp_dest"
if [ "$os" = "Darwin" ]; then
    xattr -d com.apple.quarantine "$tmp_dest" 2>/dev/null || true
fi
mv -f "$tmp_dest" "$dest"
tmp_dest=""

printf 'Installed %s\n' "$dest"
"$dest" --version || true
print_mcp_snippets "$dest"
