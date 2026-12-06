#!/usr/bin/env bash
# Let impacket's raiseChild.py (and other name-based tools) resolve the GOAD
# domains WITHOUT changing your system DNS resolver. It just appends a few
# /etc/hosts entries pointing the lab domain + DC names at their lab IPs.
#
#     sudo bash scripts/lab-hosts.sh          # add the entries
#     sudo bash scripts/lab-hosts.sh --remove # take them back out
#
# This is fully reversible and does not touch systemd-resolved / resolv.conf.
set -euo pipefail

BEGIN="# GOAD-LAB-BEGIN"
END="# GOAD-LAB-END"
ENTRIES=(
  "192.168.10.10 sevenkingdoms.local kingslanding.sevenkingdoms.local kingslanding"
  "192.168.10.11 north.sevenkingdoms.local winterfell.north.sevenkingdoms.local winterfell"
  "192.168.10.22 castelblack.north.sevenkingdoms.local castelblack"
)

[ "$(id -u)" -eq 0 ] || { echo "run as root: sudo bash scripts/lab-hosts.sh"; exit 1; }

# Always strip any previous block first (idempotent). No slashes in the markers,
# so sed's / address delimiter is safe.
sed -i "/${BEGIN}/,/${END}/d" /etc/hosts

if [ "${1:-}" = "--remove" ]; then
  echo "==> removed GOAD lab entries from /etc/hosts"
  exit 0
fi

{
  echo "$BEGIN"
  for e in "${ENTRIES[@]}"; do echo "$e"; done
  echo "$END"
} >> /etc/hosts

echo "==> added GOAD lab name resolution to /etc/hosts:"
grep -A"$(( ${#ENTRIES[@]} + 1 ))" "$BEGIN" /etc/hosts
echo "raiseChild.py can now resolve the child/parent domains. Remove later with --remove."
