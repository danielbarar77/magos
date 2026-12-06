#!/usr/bin/env bash
# Fix Kerberos "Clock skew too great": sync THIS laptop to the GOAD DC.
#
# Kerberos requires the client and the KDC (DC) to agree within ~5 minutes.
# The laptop's own NTP (systemd-timesyncd) syncs it to internet time, which
# differs from the DC's clock -- so we disable auto-NTP and step the laptop to
# the DC instead. Run (needs root) in a real terminal whenever skew returns:
#
#     sudo bash scripts/sync-time.sh
#
set -euo pipefail
DC_IP="${DC_IP:-192.168.10.11}"   # north DC (winterfell); use .10 for the root DC

[ "$(id -u)" -eq 0 ] || { echo "run as root: sudo bash scripts/sync-time.sh"; exit 1; }

echo "==> disabling automatic NTP (stops the laptop drifting back to internet time)"
timedatectl set-ntp false || true

echo "==> stepping the clock to the DC at $DC_IP"
chronyd -q "server $DC_IP iburst"

echo "==> done. Current time:"
date
echo "If skew returns later in the session, just run this again."
