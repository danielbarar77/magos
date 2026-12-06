#!/usr/bin/env bash
# Userspace setup for the AD lateral-movement AI assistant.
# No sudo, nothing touches the system: uv + Python 3.12 + tools go in .venv,
# Ollama goes in tools_bin/.  Run this yourself from the project root:
#
#     ! bash scripts/setup.sh
#
# Review it first -- it downloads uv, a standalone Python 3.12, the Python
# security tools, and the Ollama runtime.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
BIN="$HOME/.local/bin"
mkdir -p "$BIN" tools_bin
export PATH="$BIN:$PATH"

say() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }

# --- 1. uv ----------------------------------------------------------------
if ! command -v uv >/dev/null 2>&1; then
  say "Installing uv (userspace)"
  UV_TGZ="$(mktemp -d)/uv.tar.gz"
  curl -fL -o "$UV_TGZ" \
    https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-unknown-linux-gnu.tar.gz
  tar -xzf "$UV_TGZ" -C "$(dirname "$UV_TGZ")"
  find "$(dirname "$UV_TGZ")" -maxdepth 2 -name uv  -type f -exec install -m755 {} "$BIN/uv"  \;
  find "$(dirname "$UV_TGZ")" -maxdepth 2 -name uvx -type f -exec install -m755 {} "$BIN/uvx" \;
fi
uv --version

# --- 2. Python 3.12 + venv + tools ----------------------------------------
say "Installing standalone Python 3.12 (system Python untouched)"
uv python install 3.12

say "Creating .venv and installing Python security tools"
uv venv --clear --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt

# netexec (nxc): not on PyPI as a normal release -- install from git in its
# OWN isolated uv tool env so its pinned impacket can't clash with ours.
# Non-fatal: if it fails, everything else still works (only enum_host is lost).
if ! command -v nxc >/dev/null 2>&1; then
  say "Installing netexec (nxc) in an isolated tool env"
  uv tool install "git+https://github.com/Pennyw0rth/NetExec.git" \
    || echo "WARN: netexec install failed -- continuing without it (enum_host disabled)."
else
  echo "netexec (nxc) already installed; skipping."
fi

# --- 3. Ollama (userspace tarball) ----------------------------------------
if [ ! -x "tools_bin/ollama/bin/ollama" ]; then
  say "Installing Ollama runtime into tools_bin/ (no sudo; ~1.7 GB archive)"
  OLL_ARCHIVE="$(mktemp -d)/ollama.tar.zst"
  # Current Ollama ships Linux as .tar.zst (the 'latest' URL redirects to it).
  curl -fL -o "$OLL_ARCHIVE" \
    https://github.com/ollama/ollama/releases/latest/download/ollama-linux-amd64.tar.zst
  mkdir -p tools_bin/ollama
  tar -I zstd -xf "$OLL_ARCHIVE" -C tools_bin/ollama
fi
"tools_bin/ollama/bin/ollama" --version || true

say "Setup done."
cat <<'EOF'

Next steps:
  1. Start the model server (keep this terminal open):
        ! bash scripts/start-ollama.sh
     (first run downloads the qwen2.5:14b model, ~9 GB)

  2. In another terminal, from the project root:
        source .venv/bin/activate
        python -m agent.orchestrator

  3. When GOAD is up, before testing, scope the firewall to the lab:
        ! sudo bash scripts/firewall-lab-scope.sh on
EOF
