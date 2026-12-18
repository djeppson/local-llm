#!/usr/bin/env bash
# infinity-init.sh — prepare a repo directory so an Infinity Code session gets
# working shell + filesystem tools in it.
#
# Why this exists: the RAP server ("sandbox-local") starts inside <repo>/.infinity/
# and creates sandbox/rap-sandbox.log as its first act. If .infinity is not
# group-writable by the daemon's identity (system user `infinity-agent`, group
# `infinity`), create_dir_all() silently no-ops, File::create then dies with
# ENOENT, and the daemon reports only "failed to start RAP server: server
# exited before emitting port" — stderr is discarded, so the real error is
# invisible in the TUI. The result: sessions report "no shell or filesystem
# access" for no visible reason.
#
# Two layers (both decided 2026-12-17, see
# ~/projects/ia/.scratch/handoff-infinity-sandbox-tools.md):
#   1. Immediate: chmod g+w on the repo's .infinity dir.
#   2. Robust: default ACL (setfacl -d) on the parent dir so every future
#      .infinity/sandbox inherits group-rw, defeating the UMask=0007 trap.
#
# Usage:   ./infinity-init.sh [REPO_DIR]     # defaults to the current directory
set -euo pipefail

usage() { sed -n '2,/^$/p' "$0" | sed 's/^# \{0,1\}//'; exit "${1:-0}"; }

[[ ${1:-} == "-h" || ${1:-} == "--help" ]] && usage

REPO="${1:-$PWD}"
DAEMON_USER="${INFINITY_AGENT_USER:-infinity-agent}"

if [[ ! -d $REPO ]]; then
    printf 'error: %s is not a directory\n' "$REPO" >&2
    exit 1
fi

# --- layer 2 (robust, first if possible): default ACL on the PARENT ---------
# Without this, every fresh clone gets a .infinity that the daemon identity
# cannot write into, and the trap recurs per-repo forever. Default ACL does
# NOT retro-fix existing dirs, which is why layer 1 still stands below.
if command -v setfacl >/dev/null; then
    sudo setfacl -d -m "g::rwX" "$REPO" || true
    # Apply to any existing subdirs so a pre-existing .infinity is covered too.
    sudo find "$REPO" -type d -exec setfacl -d -m "g::rwX" {} + 2>/dev/null || true
else
    printf 'warn: setfacl not found; falling back to chmod only\n' >&2
fi

# --- layer 1 (immediate): make .infinity group-writable --------------------
INF="$REPO/.infinity"
if [[ -e $INF && ! -w $INF ]]; then
    printf 'note: .infinity is not writable; fixing permissions\n'
    sudo chown -R ":$(id -gn)" "$INF" 2>/dev/null || true
    sudo chmod -R g+w "$INF"
elif [[ ! -e $INF ]]; then
    mkdir -p "$INF"
fi

# --- prerequisites check ---------------------------------------------------
missing=0
for bin in bwrap; do
    command -v "$bin" >/dev/null || { printf 'error: %s not found (RAP tool execution needs it)\n' "$bin" >&2; missing=1; }
done
# The daemon user is a system account, and `command -v` can't see it (users
# aren't executables on PATH). getent/id resolves against NSS the way systemd
# does — that's the check that actually reflects whether the daemon identity
# exists. bwrap above stays a command -v check because it IS an executable.
if ! id "$DAEMON_USER" >/dev/null 2>&1; then
    printf 'warn: no passwd entry for %s — RAP tools will run under the current user\n' "$DAEMON_USER" >&2
else
    printf 'OK: daemon identity %s resolved (uid %s)\n' "$DAEMON_USER" "$(id -u "$DAEMON_USER")"
fi

if [[ $missing -eq 0 ]]; then
    printf 'OK: repo ready for Infinity Code:\n'
    printf '    %s\n' "$REPO"
    printf 'next: start an Infinity Code session here; TUI auto-installs RA.\n'
fi

exit "$missing"