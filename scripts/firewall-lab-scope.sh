#!/usr/bin/env bash
# Optional network hardening (defence-in-depth).  The PRIMARY scope control
# is in code: agent/tools.py::assert_in_scope refuses any target outside the
# lab subnet, and every action is human-approved.  This script adds a kernel
# backstop so a mistyped/hallucinated command can't even reach the wire
# outside GOAD.
#
# It confines a DEDICATED user so your own traffic is never touched. Create
# one once, then run the agent as that user:
#
#     sudo useradd -m -s /bin/bash goadagent
#     # (give goadagent read access to this project dir, or clone it there)
#     sudo -u goadagent bash -c 'cd <project> && source .venv/bin/activate && python -m agent.orchestrator'
#
# Usage (needs root for nftables):
#     sudo bash scripts/firewall-lab-scope.sh on     # enable confinement
#     sudo bash scripts/firewall-lab-scope.sh off    # remove it
#
set -euo pipefail

LAB_SUBNET="${LAB_SUBNET:-192.168.10.0/24}"
WG_PEER="${WG_PEER:-10.99.0.2}"
AGENT_USER="${AGENT_USER:-goadagent}"
TABLE="goad_scope"

[ "$(id -u)" -eq 0 ] || { echo "run as root (sudo)"; exit 1; }
AGENT_UID="$(id -u "$AGENT_USER" 2>/dev/null || true)"

case "${1:-}" in
  on)
    [ -n "$AGENT_UID" ] || { echo "user '$AGENT_USER' does not exist; see header"; exit 1; }
    nft delete table inet "$TABLE" 2>/dev/null || true
    nft -f - <<EOF
table inet $TABLE {
    chain out {
        type filter hook output priority 0; policy accept;
        # Only restrict the dedicated agent uid; everyone else is untouched.
        meta skuid != $AGENT_UID accept
        # The agent may talk to: loopback (Ollama), the lab, the wg peer.
        oifname "lo" accept
        ip daddr $LAB_SUBNET accept
        ip daddr $WG_PEER accept
        # DNS so name-based tooling still works (optional; comment to tighten).
        udp dport 53 accept
        tcp dport 53 accept
        # Everything else from the agent is dropped.
        counter drop
    }
}
EOF
    echo "confinement ON: uid $AGENT_UID ($AGENT_USER) limited to $LAB_SUBNET"
    ;;
  off)
    nft delete table inet "$TABLE" 2>/dev/null && echo "confinement OFF" || echo "nothing to remove"
    ;;
  status)
    nft list table inet "$TABLE" 2>/dev/null || echo "not active"
    ;;
  *)
    echo "usage: sudo bash $0 {on|off|status}"; exit 1;;
esac
