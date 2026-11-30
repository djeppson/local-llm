#!/usr/bin/env bash
#
# renew-tls.sh — renew and deploy the dj7900-local TLS cert, in one script.
#
# The cert is issued for you in AWS (certbot in a Lambda, DNS-01 via Route 53,
# bundle dropped in S3, re-issuance triggered by a DynamoDB TTL — see the
# "TLS Certificate Renewal" section of this repo's README.md). This script is
# the whole host-side half:
# fetch the newest bundle from S3, pick the freshest one, and install it into
# nginx-local with a full validate → backup → install → reload → verify pass.
#
# Idempotent: re-run it any time; if S3 holds nothing newer than the cert
# already live, it exits without touching anything.
#
# Credentials are yours to arrange — this script only reads your ~/.aws via a
# profile. It never creates, stores, or modifies keys.
#
# Usage:
#   bin/renew-tls.sh            renew + deploy (reads its config from .env)
#   bin/renew-tls.sh --check    just report the live cert (no .env, no AWS, no changes)
#
# Configuration: copy .env.example to .env (same directory, gitignored) and
# fill in the four values. Every value is required — the script refuses to run
# without them, so it can never act on a guessed bucket, profile, or region.
# Local paths are fixed relative to this script, not config: nginx mounts
# certs/ (live files flat in it); bundles stage in certs/pending/ and that
# dir is wiped after every completed run, so nothing accumulates.
#
# Optional env for one-offs:
#   ENV_FILE=<path>   use a different config file (default: ./.env, next to this script)
#   SKIP_FETCH=1      deploy a bundle already in certs/pending/ — no AWS call (rehearsal / first run)
#   DRY_RUN=1         stop after picking + validating; don't touch anything live
#
set -Eeuo pipefail

# --- constants (describe this fixed setup — not config, so no .env entries) ---
DOMAIN="dj7900-local.darrenjeppson.com"
CONTAINER="nginx-local"
SERVICE="nginx-local"
FILES=(cert.pem chain.pem fullchain.pem privkey.pem)
WARN_DAYS=14
AWS_CLI_IMAGE="amazon/aws-cli:latest"
# Local layout, fixed relative to this script (not config): nginx mounts
# certs/ with the live files flat in it; S3 bundles stage in certs/pending/.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CERTS_DIR="$(cd "$SCRIPT_DIR/.." && pwd)/certs"
PENDING_DIR="$CERTS_DIR/pending"
LIVE_CERT_DIR="$CERTS_DIR"

SKIP_FETCH="${SKIP_FETCH:-0}"
DRY_RUN="${DRY_RUN:-0}"

log() { printf '\033[1;34m[ %s ]\033[0m %s\n' "${BASH_LINENO[0]}" "$*"; }
err() { printf '\033[1;31m[FAIL]   %s\n' "$*" >&2; }
die() { err "$*"; exit 1; }

# --- --check: read-only watchdog ----------------------------------------------
# Reports the cert actually being served on :443 and exits non-zero if it's
# expired or within WARN_DAYS of expiry. No AWS, no changes — cron/alert ready.
if [ "${1:-}" = "--check" ]; then
  HOST="${HOST:-127.0.0.1}"
  cert_pem="$(echo | openssl s_client -connect "$HOST:443" -servername "$DOMAIN" 2>/dev/null \
    | openssl x509 -outform PEM 2>/dev/null)" \
    || { echo "FAIL: could not read a certificate from $HOST:443 (domain: $DOMAIN)" >&2; exit 2; }
  subject="$(printf '%s' "$cert_pem" | openssl x509 -noout -subject)"
  end_raw="$(printf '%s' "$cert_pem" | openssl x509 -noout -enddate | sed 's/^notAfter=//')"
  end_epoch="$(date -d "$end_raw" +%s)"; now="$(date +%s)"
  days_left=$(( (end_epoch - now) / 86400 ))
  echo "cert:     $subject"
  echo "notAfter: $end_raw"
  echo "validity: $days_left day(s) remaining"
  if [ "$days_left" -lt 0 ]; then
    echo "EXPIRED $(( -days_left )) day(s) ago — run: bin/renew-tls.sh" >&2; exit 1
  elif [ "$days_left" -lt "$WARN_DAYS" ]; then
    echo "EXPIRING SOON ($days_left d < $WARN_DAYS) — run: bin/renew-tls.sh" >&2; exit 1
  else
    echo "OK"; exit 0
  fi
fi

# --- config from .env — required, no defaults ---------------------------------
# Config comes from .env (same directory, or ENV_FILE). Every value below must
# be explicitly provided — the script refuses to run without them rather than
# fall back to a guessed bucket, profile, or region. No secrets live in the
# file: the named AWS profile holds the credentials.
ENV_FILE="${ENV_FILE:-$SCRIPT_DIR/../.env}"

if [ -f "$ENV_FILE" ]; then
  # Simple KEY=VALUE loader: full-line # comments, optional surrounding quotes.
  # Values already set in the environment win (dotenv semantics).
  while IFS= read -r line || [ -n "$line" ]; do
    line="${line%$'\r'}"
    line="${line#"${line%%[![:space:]]*}"}"; line="${line%"${line##*[![:space:]]}"}"
    [ -z "$line" ] && continue
    case "$line" in "#"*) continue ;; esac
    case "$line" in *"="*) ;; *) die "malformed line in $ENV_FILE (expected KEY=VALUE): $line" ;; esac
    key="${line%%=*}"; val="${line#*=}"
    case "$val" in
      \"*\") val="${val#\"}"; val="${val%\"}" ;;
      \'*\') val="${val#\'}"; val="${val%\'}" ;;
    esac
    printf '%s' "$key" | grep -Eq '^[A-Za-z_][A-Za-z0-9_]*$' || die "invalid key in $ENV_FILE: $key"
    [ -n "${!key:-}" ] && continue   # already set in the environment — leave it
    export "$key=$val"
  done < "$ENV_FILE"
else
  log "no .env found at $ENV_FILE — all config must come from the environment"
fi

missing=()
for var in S3_BUCKET S3_PREFIX AWS_PROFILE AWS_REGION; do
  [ -n "${!var:-}" ] || missing+=("$var")
done
if [ "${#missing[@]}" -gt 0 ]; then
  err "missing required config: ${missing[*]}"
  err "set them in $ENV_FILE (copy .env.example from the same directory and fill it in)"
  exit 1
fi

# --- full renewal -------------------------------------------------------------
# 1. fetch the bundle(s) from S3
if [ "$SKIP_FETCH" = 1 ]; then
  log "SKIP_FETCH=1 — using existing bundle dir(s) under: $PENDING_DIR"
else
  command -v podman >/dev/null || die "podman not found (needed for the one-shot aws-cli container)"
  log "Fetching s3://$S3_BUCKET/$S3_PREFIX/ into $PENDING_DIR (profile: $AWS_PROFILE)"
  mkdir -p "$PENDING_DIR"
  # One-shot container: no aws-cli installed on the host. ~/.aws is mounted
  # read-only; the aws-cli image runs as root, so the profile is read from /root/.aws.
  podman run --rm \
    -v "$HOME/.aws:/root/.aws:ro" \
    -v "$PENDING_DIR:/bundle" \
    -e AWS_PROFILE="$AWS_PROFILE" \
    -e AWS_REGION="$AWS_REGION" \
    "$AWS_CLI_IMAGE" \
    s3 sync "s3://$S3_BUCKET/$S3_PREFIX/" /bundle \
    || die "S3 fetch failed — check AWS_PROFILE credentials, S3_BUCKET name, and network"
fi
# Bundles land world-readable (S3 sync's default umask) — tighten before
# anything else touches them.
if [ -d "$PENDING_DIR" ]; then
  chmod 700 "$PENDING_DIR"
  find "$PENDING_DIR" -name privkey.pem -exec chmod 600 {} +
fi

# 2. pick the newest bundle (a dir holding all four files; newest by leaf notAfter)
#    Handles both a flat layout (files at the top of the staging dir) and a nested one.
newest_dir=""; newest_epoch=0; newest_end=""
while IFS= read -r -d '' fc; do
  d="$(dirname "$fc")"
  for f in "${FILES[@]}"; do [ -s "$d/$f" ] || continue 2; done
  end_raw="$(openssl x509 -in "$d/cert.pem" -noout -enddate 2>/dev/null | sed 's/^notAfter=//')" || continue
  epoch="$(date -d "$end_raw" +%s 2>/dev/null)" || continue
  if [ "$epoch" -gt "$newest_epoch" ]; then newest_epoch=$epoch; newest_dir=$d; newest_end=$end_raw; fi
done < <(find "$PENDING_DIR" -maxdepth 4 -type f -name fullchain.pem -print0)
[ -n "$newest_dir" ] || die "no cert bundle (all of ${FILES[*]}) found under $PENDING_DIR"
SRC="$newest_dir"
log "Newest bundle: $SRC (notAfter $newest_end)"

# 3. freshness gate: skip if the live cert is already as fresh or newer
if [ -s "$LIVE_CERT_DIR/cert.pem" ]; then
  live_end="$(openssl x509 -in "$LIVE_CERT_DIR/cert.pem" -noout -enddate | sed 's/^notAfter=//')"
  live_epoch="$(date -d "$live_end" +%s)"
  log "Currently live: $LIVE_CERT_DIR (notAfter $live_end)"
  if [ "$newest_epoch" -le "$live_epoch" ]; then
    log "S3 bundle is not newer than the live cert — nothing to do."
    if [ "$DRY_RUN" = 1 ]; then
      log "DRY_RUN=1 — leaving staging dir in place: $PENDING_DIR"
    else
      log "Removing staging dir: $PENDING_DIR"
      rm -rf "$PENDING_DIR"
    fi
    exit 0
  fi
fi

# 4. validate the bundle (fail before touching anything live)
log "Validating bundle in $SRC"
openssl x509 -in "$SRC/cert.pem" -noout -subject -dates || die "cert.pem does not parse as a certificate"
openssl x509 -in "$SRC/cert.pem" -noout -checkend 0 >/dev/null || die "cert.pem is already expired"
openssl x509 -in "$SRC/cert.pem" -noout -checkend $((WARN_DAYS * 86400)) >/dev/null \
  || log "WARNING: cert expires in less than ${WARN_DAYS} days"
openssl pkey -in "$SRC/privkey.pem" -noout || die "privkey.pem does not parse as a private key"
diff <(openssl x509 -in "$SRC/cert.pem" -noout -pubkey) \
     <(openssl pkey -in "$SRC/privkey.pem" -pubout) \
  || die "privkey.pem does not match cert.pem"
openssl verify -CAfile "$SRC/chain.pem" "$SRC/cert.pem" >/dev/null || die "chain.pem does not verify cert.pem"
openssl x509 -in "$SRC/cert.pem" -noout -ext subjectAltName | grep -q "$DOMAIN" \
  || die "cert.pem SAN does not include $DOMAIN"
if ! diff <(sed '/^\s*$/d' "$SRC/fullchain.pem") \
          <(sed '/^\s*$/d' "$SRC/cert.pem" "$SRC/chain.pem") >/dev/null; then
  log "WARNING: fullchain.pem is not exactly cert.pem + chain.pem — double-check order"
fi

if [ "$DRY_RUN" = 1 ]; then
  log "DRY_RUN=1 — would back up, install into $LIVE_CERT_DIR, and restart $SERVICE"
  exit 0
fi

# 5. back up the current live certs
DST="$LIVE_CERT_DIR"
[ -d "$DST" ] || die "live cert dir not found: $DST (is nginx-local deployed?)"
BAK="$(dirname "$DST")/certs-bak-$(date +%Y%m%d-%H%M%S)"
log "Backing up live certs to $BAK"
cp -a "$DST" "$BAK"
restore_backup() { log "Rolling back install from $BAK"; cp -a "$BAK"/. "$DST"/; }

# 6. install (any error here rolls the install back)
log "Installing bundle into $DST"
trap 'restore_backup' ERR
for f in "${FILES[@]}"; do cp "$SRC/$f" "$DST/$f"; done
chmod 600 "$DST/privkey.pem"
trap - ERR

# 7. syntax-check the live config; roll back if broken
if podman ps --format '{{.Names}}' | grep -qx "$CONTAINER"; then
  log "Running nginx -t in container $CONTAINER"
  if ! sudo podman exec "$CONTAINER" nginx -t; then
    err "nginx -t failed — restoring previous certs (running service was untouched)"
    restore_backup; exit 1
  fi
else
  log "Container $CONTAINER not running — skipping nginx -t (restart will surface config errors)"
fi

# 8. restart the service
log "Restarting service $SERVICE"
sudo systemctl restart "$SERVICE"

# 9. verify the live endpoint now serves the new cert
log "Verifying live endpoint"
sleep 2
live_enddate="$(echo | openssl s_client -connect 127.0.0.1:443 -servername "$DOMAIN" 2>/dev/null \
  | openssl x509 -noout -enddate)" || die "could not read live certificate from :443"
new_enddate="$(openssl x509 -in "$SRC/cert.pem" -noout -enddate)"
[ "$live_enddate" = "$new_enddate" ] || die "live cert on :443 is not the new one (live: $live_enddate)"
curl -fsS --resolve "$DOMAIN:443:127.0.0.1" "https://$DOMAIN/health" || die "Open WebUI /health check failed over TLS"

echo
log "SUCCESS: $DOMAIN is serving the new certificate ($new_enddate)"
log "Removing staging dir: $PENDING_DIR (rotation complete)"
rm -rf "$PENDING_DIR"
