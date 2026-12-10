#!/usr/bin/env bash
# Install, cache and expose the QNX SDP on a CI runner.
#
#   sdp.sh check     decide whether this run has what it needs (secrets, licence consent)
#   sdp.sh unpack    decrypt a restored cache file into $HOME
#   sdp.sh install   headless install from the maintainer's own myQNX account and licence
#   sdp.sh pack      encrypt the installed SDP into the cache file
#   sdp.sh env       export the SDP environment to later workflow steps
#   sdp.sh cleanup   remove the SDP, the licence and the cache file from the runner
#
# Nothing from the SDP is ever written to logs, artifacts or an unencrypted cache.
set -euo pipefail

SDP_DIR="${SETUP_QNX_SDP_DIR:-$HOME/qnx800}"
LICENSE_DIR="$HOME/.qnx"
QSC_DIR="${SETUP_QNX_QSC_DIR:-$HOME/qnx}"
STATE_DIR="${SETUP_QNX_STATE_DIR:-${RUNNER_TEMP:-/tmp}/setup-qnx}"
CACHE_FILE="$STATE_DIR/sdp.tar.zst.enc"
CACHE_MAC="$CACHE_FILE.mac"
QSC_URL="${SETUP_QNX_QSC_URL:-https://www.qnx.com/download/download/79441/qnx-setup-2.0.4-202501021438-linux.run}"
BASELINE="${SETUP_QNX_BASELINE:-qnx800}"
PACKAGE="${SETUP_QNX_PACKAGE:-com.qnx.qnx800}"

say()    { printf '%s\n' "$*"; }
notice() { printf '::notice title=setup-qnx::%s\n' "$*"; }
fail()   { printf '::error title=setup-qnx::%s\n' "$*"; exit 1; }
output() { [ -n "${GITHUB_OUTPUT:-}" ] && printf '%s=%s\n' "$1" "$2" >> "$GITHUB_OUTPUT"; return 0; }

need() {
  local name
  for name in "$@"; do
    [ -n "${!name:-}" ] || return 1
  done
}

# Print the end of an installer log when a step fails, with the account's secrets and anything
# shaped like a licence key removed. Installer messages are not QNX software.
show_log() {
  [ -f "$1" ] || return 0
  say "Last lines of the installer output:"
  tail -n 25 "$1" | awk -v a="${MYQNX_PASSWORD:-}" -v b="${QNX_LICENSE_KEY:-}" '
    { line = $0
      if (a != "") { while ((i = index(line, a)) > 0) line = substr(line, 1, i - 1) "<hidden>" substr(line, i + length(a)) }
      if (b != "") { while ((i = index(line, b)) > 0) line = substr(line, 1, i - 1) "<hidden>" substr(line, i + length(b)) }
      gsub(/[A-Za-z0-9]{4,}(-[A-Za-z0-9]{4,}){2,}/, "<hidden>", line)
      print "  " line }'
}

# HMAC-SHA256 of a file, keyed with the passphrase. The passphrase is read from the environment, so it
# never appears on a command line.
mac_of() {
  QNX_CACHE_PASSPHRASE="$QNX_CACHE_PASSPHRASE" python3 -c '
import hashlib, hmac, os, sys
mac = hmac.new(os.environ["QNX_CACHE_PASSPHRASE"].encode(), digestmod=hashlib.sha256)
with open(sys.argv[1], "rb") as handle:
    for chunk in iter(lambda: handle.read(1 << 20), b""):
        mac.update(chunk)
print(mac.hexdigest())' "$1"
}

cmd_check() {
  mkdir -p "$STATE_DIR"
  if ! need MYQNX_USER MYQNX_PASSWORD QNX_CACHE_PASSPHRASE; then
    notice "Skipped: the QNX secrets are not available to this run. Pull requests from forks never receive secrets, so QNX tests run after merge or from a branch in this repository."
    output skipped true
    return 0
  fi
  if [ "${ACCEPT_QNX_LICENSE:-false}" != "true" ]; then
    fail "Set accept-qnx-license: true. The install accepts the QNX licence terms on behalf of the account in MYQNX_USER, so the account owner has to opt in."
  fi
  output skipped false
}

cmd_unpack() {
  if [ ! -f "$CACHE_FILE" ] || [ ! -f "$CACHE_MAC" ]; then
    output restored false
    return 0
  fi
  if [ "$(mac_of "$CACHE_FILE")" != "$(cat "$CACHE_MAC")" ]; then
    notice "The cached SDP did not match its checksum (changed passphrase or damaged cache). Installing again."
    rm -f "$CACHE_FILE" "$CACHE_MAC"
    output restored false
    return 0
  fi
  openssl enc -d -aes-256-ctr -pbkdf2 -iter 200000 -pass env:QNX_CACHE_PASSPHRASE -in "$CACHE_FILE" \
    | zstd -d -T0 | tar -C "$HOME" -xf -
  rm -f "$CACHE_FILE" "$CACHE_MAC"
  [ -f "$SDP_DIR/qnxsdp-env.sh" ] || fail "The cached SDP is incomplete. Delete the setup-qnx cache and run again."
  say "SDP restored from the encrypted cache."
  notice "QNX SDP 8.0 was restored from the encrypted cache."
  output restored true
}

cmd_install() {
  local installer="$STATE_DIR/qnx-setup.run" cookies="$STATE_DIR/myqnx.cookies"
  local clt="$QSC_DIR/qnxsoftwarecenter/qnxsoftwarecenter_clt"
  mkdir -p "$LICENSE_DIR" "$STATE_DIR"

  # QNX's download host sometimes does not answer a runner's first connection, so both requests retry.
  local retry=(--retry 5 --retry-delay 15 --retry-all-errors --connect-timeout 30)
  local status=0

  say "Signing in to myQNX."
  curl --silent --show-error --fail --location "${retry[@]}" --cookie-jar "$cookies" \
    --form-string "userlogin=$MYQNX_USER" --form-string "password=$MYQNX_PASSWORD" \
    --output "$STATE_DIR/login.html" https://www.qnx.com/account/login.html \
    || fail "Could not reach the myQNX sign-in page from this runner. Run the job again."
  # myQNX answers a wrong email or password with a normal page, so the page text has to be checked.
  if grep -qi "invalid email address or password" "$STATE_DIR/login.html"; then
    rm -f "$STATE_DIR/login.html" "$cookies"
    fail "myQNX rejected the email or password. Check the MYQNX_USER and MYQNX_PASSWORD secrets."
  fi
  rm -f "$STATE_DIR/login.html"

  say "Downloading QNX Software Center."
  curl --silent --show-error --fail --location "${retry[@]}" --cookie "$cookies" --output "$installer" "$QSC_URL" \
    || status=$?
  rm -f "$cookies"
  case "$status" in
    0) ;;
    6|7|28|35|56) fail "Could not reach QNX's download server from this runner (curl error $status) after several tries. Run the job again." ;;
    *) fail "Could not download QNX Software Center (curl error $status). The account needs a QNX licence deployed to it." ;;
  esac
  head -c 4 "$installer" | grep -q . || fail "The QNX Software Center download was empty."
  if head -c 512 "$installer" | grep -qi '<html'; then
    local title
    title="$(tr -d '\r\n' < "$installer" | sed -n 's/.*<title>\([^<]*\)<\/title>.*/\1/p' | cut -c1-80)"
    rm -f "$installer"
    fail "myQNX returned a web page (\"${title:-no title}\") instead of the installer. The account may have no licence deployed to it yet."
  fi
  chmod +x "$installer"

  say "Installing QNX Software Center."
  "$installer" force-override disable-auto-start agree-to-license-terms "$QSC_DIR" > "$STATE_DIR/qsc-install.log" 2>&1 \
    || { show_log "$STATE_DIR/qsc-install.log"; fail "QNX Software Center did not install."; }
  rm -f "$installer"

  # QNX documents both ways: -addLicenseKey with a key, or -syncLicenseKeys with -activateAll when the
  # account has one licence deployed to it. The second needs no key on the runner.
  if [ -n "${QNX_LICENSE_KEY:-}" ]; then
    say "Adding the licence key."
    "$clt" -syncLicenseKeys -myqnx.user "$MYQNX_USER" -myqnx.password "$MYQNX_PASSWORD" \
      -addLicenseKey "$QNX_LICENSE_KEY" > "$STATE_DIR/qsc-license.log" 2>&1 \
      || { show_log "$STATE_DIR/qsc-license.log"; fail "The licence key was not accepted for this myQNX account."; }
  else
    say "Fetching the licence deployed to this myQNX account."
    "$clt" -syncLicenseKeys -myqnx.user "$MYQNX_USER" -myqnx.password "$MYQNX_PASSWORD" \
      -activateAll > "$STATE_DIR/qsc-license.log" 2>&1 \
      || { show_log "$STATE_DIR/qsc-license.log"; fail "No licence could be activated for this myQNX account. Deploy the licence to the account in the myQNX License Manager, or pass license-key."; }
  fi

  say "Installing QNX SDP 8.0. This takes a while on the first run."
  "$clt" -myqnx.user "$MYQNX_USER" -myqnx.password "$MYQNX_PASSWORD" \
    -cleanInstall -mirrorBaseline "$BASELINE" -installBaseline "$PACKAGE" -destination "$SDP_DIR" \
    > "$STATE_DIR/qsc-sdp.log" 2>&1 \
    || { show_log "$STATE_DIR/qsc-sdp.log"; fail "The SDP did not install."; }

  if [ ! -f "$SDP_DIR/qnxsdp-env.sh" ]; then
    show_log "$STATE_DIR/qsc-sdp.log"
    fail "The installer finished but there is no SDP at the destination. The account may have no active QNX SDP 8.0 licence."
  fi
  rm -rf "$QSC_DIR"
  say "SDP installed."
  notice "QNX SDP 8.0 was installed on this runner from the licence deployed to the myQNX account."
}

cmd_pack() {
  mkdir -p "$STATE_DIR"
  rm -f "$LICENSE_DIR"/myqnxcookies.auth
  tar -C "$HOME" -cf - "$(basename "$SDP_DIR")" .qnx | zstd -T0 -3 \
    | openssl enc -aes-256-ctr -pbkdf2 -iter 200000 -salt -pass env:QNX_CACHE_PASSPHRASE -out "$CACHE_FILE"
  mac_of "$CACHE_FILE" > "$CACHE_MAC"
  say "Encrypted SDP cache: $(du -h "$CACHE_FILE" | cut -f1)."
}

cmd_env() {
  [ -f "$SDP_DIR/qnxsdp-env.sh" ] || fail "No SDP at $SDP_DIR."
  # shellcheck disable=SC1091
  ( set +u; source "$SDP_DIR/qnxsdp-env.sh" > /dev/null
    {
      printf 'QNX_HOST=%s\n' "$QNX_HOST"
      printf 'QNX_TARGET=%s\n' "$QNX_TARGET"
      printf 'QNX_CONFIGURATION_EXCLUSIVE=%s\n' "${QNX_CONFIGURATION_EXCLUSIVE:-}"
      printf 'QNX_CONFIGURATION=%s\n' "${QNX_CONFIGURATION:-}"
      printf 'SETUP_QNX_SDP=%s\n' "$SDP_DIR"
      printf 'SETUP_QNX_ARCH=%s\n' "${SETUP_QNX_ARCH:-x86_64}"
      printf 'SETUP_QNX_TOOLCHAIN=%s\n' "${SETUP_QNX_TOOLCHAIN:-}"
    } >> "${GITHUB_ENV:-/dev/null}"
    {
      printf '%s\n' "$QNX_HOST/usr/bin"
    } >> "${GITHUB_PATH:-/dev/null}"
  )
  local version
  version="$(sed -n 's/.*<version>\(.*\)<\/version>.*/\1/p' "$SDP_DIR"/.packages/*/*.xml 2>/dev/null | sort -V | tail -1 || true)"
  output sdp-dir "$SDP_DIR"
  output sdp-version "${version:-8.0}"
}

cmd_cleanup() {
  rm -rf "$SDP_DIR" "$LICENSE_DIR" "$QSC_DIR" "$STATE_DIR"
  say "Removed the SDP and the licence from this runner."
}

case "${1:-}" in
  check|unpack|install|pack|env|cleanup) "cmd_$1" ;;
  *) echo "usage: sdp.sh check|unpack|install|pack|env|cleanup" >&2; exit 2 ;;
esac
