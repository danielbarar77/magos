"""Central configuration for the AD lateral-movement AI assistant.

Everything here is tuned for the GOAD lab reachable over the `wg0`
WireGuard interface. Nothing in this project is meant to run against
any host outside LAB_SUBNET -- see agent/tools.py::assert_in_scope.
"""
from __future__ import annotations

import os
from pathlib import Path

# --- Lab scope -------------------------------------------------------------
# GOAD subnet as routed over wg0 (from `ip route`: 192.168.10.0/24 dev wg0).
# This is a HARD boundary: the agent refuses to target anything outside it.
LAB_SUBNET = os.environ.get("LAB_SUBNET", "192.168.10.0/24")

# Optional convenience defaults you can pre-fill for GOAD (edit to taste).
# These are only *suggestions* surfaced to the model; it still must ask you.
DEFAULT_DOMAIN = os.environ.get("LAB_DOMAIN", "sevenkingdoms.local")
DEFAULT_DC_IP = os.environ.get("LAB_DC_IP", "")  # e.g. 192.168.10.10

# --- Model -----------------------------------------------------------------
# qwen2.5:14b = stronger planning/tool-calling (~9 GB RAM, CPU-only).
# Set OLLAMA_MODEL=qwen2.5:7b to fall back to the lighter model if RAM is tight.
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "qwen2.5:14b")
OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")

# --- Paths -----------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
LOOT_DIR = DATA_DIR / "loot"          # hashes, secretsdump output
BH_DIR = DATA_DIR / "bloodhound"      # bloodhound-python JSON output
SESSION_LOG = DATA_DIR / "session.log"
TRANSCRIPT = DATA_DIR / "transcript.log"  # clean screen transcript, for --replay
WORDLIST = DATA_DIR / "wordlist.txt"     # short seeded weak-password list
USERS_FILE = DATA_DIR / "users.txt"      # auto-built from collected data

for _d in (DATA_DIR, LOOT_DIR, BH_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# Where the venv's tool binaries live (bloodhound-python, nxc, impacket).
VENV_BIN = PROJECT_ROOT / ".venv" / "bin"

# How long any single tool invocation may run before we kill it (seconds).
TOOL_TIMEOUT = int(os.environ.get("TOOL_TIMEOUT", "300"))
