#!/usr/bin/env bash
# Boot QNX 8.0 in QEMU on the runner and run a command on it.
#
#   target.sh up              build a QNX image with mkqnximage and boot it
#   target.sh run <script>    copy $SETUP_QNX_FILES and the script to the target, run it there
#   target.sh down            stop the target
#
# The target is reached over SSH on a forwarded local port, the way QNX's own
# pipeline guide does it. The image never leaves the runner.
set -euo pipefail

STATE_DIR="${SETUP_QNX_STATE_DIR:-${RUNNER_TEMP:-/tmp}/setup-qnx}"
TARGET_DIR="$STATE_DIR/target"
PORT="${SETUP_QNX_SSH_PORT:-5500}"
TARGET_USER="${SETUP_QNX_TARGET_USER:-qnxuser}"
TARGET_PASS="${SETUP_QNX_TARGET_PASSWORD:-qnxuser}"
ARCH="${SETUP_QNX_ARCH:-x86_64}"
CPUS="${SETUP_QNX_TARGET_CPUS:-2}"
MEMORY="${SETUP_QNX_TARGET_MEMORY:-1G}"
BOOT_TIMEOUT="${SETUP_QNX_BOOT_TIMEOUT:-300}"
TEST_TIMEOUT="${SETUP_QNX_TEST_TIMEOUT:-1800}"
SSH_OPTS=(-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -o ConnectTimeout=5)

say()    { printf '%s\n' "$*"; }
notice() { printf '::notice title=setup-qnx::%s\n' "$*"; }
warn()   { printf '::warning title=setup-qnx::%s\n' "$*"; }
fail()   { printf '::error title=setup-qnx::%s\n' "$*"; exit 1; }
output() { [ -n "${GITHUB_OUTPUT:-}" ] && printf '%s=%s\n' "$1" "$2" >> "$GITHUB_OUTPUT"; return 0; }

on_target() { sshpass -p "$TARGET_PASS" ssh -p "$PORT" "${SSH_OPTS[@]}" "$TARGET_USER@localhost" "$@"; }
# Newer scp speaks SFTP by default; fall back to the older protocol if the target has no SFTP server.
to_target() {
  sshpass -p "$TARGET_PASS" scp -P "$PORT" "${SSH_OPTS[@]}" -r "$@" 2> /dev/null \
    || sshpass -p "$TARGET_PASS" scp -O -P "$PORT" "${SSH_OPTS[@]}" -r "$@"
}

cmd_up() {
  [ "$ARCH" = "x86_64" ] || fail "Only x86_64 targets are supported in this version."
  [ -n "${SETUP_QNX_SDP:-}" ] || fail "The SDP environment is not set. Run the setup step first."
  mkdir -p "$TARGET_DIR"
  cd "$TARGET_DIR"

  say "Building the QNX image."
  # shellcheck disable=SC1091,SC2086
  ( set +u; source "$SETUP_QNX_SDP/qnxsdp-env.sh" > /dev/null
    mkqnximage --type=qemu --arch="$ARCH" --build ${SETUP_QNX_IMAGE_OPTIONS:-} > "$STATE_DIR/mkqnximage.log" 2>&1 ) \
    || { tail -n 30 "$STATE_DIR/mkqnximage.log"; fail "mkqnximage could not build the image."; }
  if [ ! -f output/ifs.bin ] || [ ! -f output/disk-qemu.vmdk ]; then
    fail "mkqnximage did not produce a bootable image."
  fi

  local accel=(-cpu max)
  if [ -w /dev/kvm ]; then
    accel=(-enable-kvm -cpu max)
    output acceleration kvm
  else
    warn "KVM is not available on this runner. QNX runs under software emulation, which is much slower."
    output acceleration tcg
  fi

  say "Booting QNX."
  qemu-system-x86_64 -smp "$CPUS" "${accel[@]}" -m "$MEMORY" \
    -drive file=output/disk-qemu.vmdk,if=ide,id=drv0 \
    -netdev "user,id=net0,hostfwd=tcp:127.0.0.1:$PORT-:22" -device virtio-net-pci,netdev=net0 \
    -kernel output/ifs.bin \
    -object rng-random,filename=/dev/urandom,id=rng0 -device virtio-rng-pci,rng=rng0 \
    -monitor none -display none -serial "file:$STATE_DIR/serial.log" \
    -pidfile "$STATE_DIR/qemu.pid" -daemonize

  local started=$SECONDS
  until on_target true 2> /dev/null; do
    if [ $((SECONDS - started)) -ge "$BOOT_TIMEOUT" ]; then
      tail -n 30 "$STATE_DIR/serial.log" 2> /dev/null || true
      fail "QNX did not answer on SSH within ${BOOT_TIMEOUT}s."
    fi
    kill -0 "$(cat "$STATE_DIR/qemu.pid" 2> /dev/null)" 2> /dev/null || fail "QEMU exited during boot."
    sleep 2
  done
  local uname
  uname="$(on_target uname -a)"
  say "Target is up after $((SECONDS - started))s: $uname"
  output target-uname "$uname"
}

cmd_run() {
  local script="$1" log="$STATE_DIR/test.log" status=0
  on_target "mkdir -p work/lib work/bin"
  if [ -n "${SETUP_QNX_FILES:-}" ]; then
    local item
    while IFS= read -r item; do
      [ -n "$item" ] || continue
      # shellcheck disable=SC2086
      for path in $item; do
        [ -e "$path" ] || fail "files: '$path' does not exist on the runner."
        to_target "$path" "$TARGET_USER@localhost:work/"
      done
    done <<< "$SETUP_QNX_FILES"
  fi
  to_target "$script" "$TARGET_USER@localhost:work/.setup-qnx-test.sh"

  say "Running the tests on QNX."
  set +e
  # The variables in the remote command are expanded on the target, not here.
  # shellcheck disable=SC2016
  timeout "$TEST_TIMEOUT" sshpass -p "$TARGET_PASS" ssh -p "$PORT" "${SSH_OPTS[@]}" "$TARGET_USER@localhost" \
    'cd work && export LD_LIBRARY_PATH="$PWD:$PWD/lib:$LD_LIBRARY_PATH" PATH="$PWD:$PWD/bin:$PATH" && sh ./.setup-qnx-test.sh' \
    2>&1 | tee "$log"
  status=${PIPESTATUS[0]}
  set -e
  [ "$status" -ne 124 ] || warn "The tests were stopped after ${TEST_TIMEOUT}s."
  printf '%s\n' "$status" > "$STATE_DIR/test.status"
  output test-exit-code "$status"
  output test-log "$log"
}

cmd_down() {
  if [ -f "$STATE_DIR/qemu.pid" ]; then
    kill "$(cat "$STATE_DIR/qemu.pid")" 2> /dev/null || true
    rm -f "$STATE_DIR/qemu.pid"
  fi
  rm -rf "$TARGET_DIR"
}

case "${1:-}" in
  up) cmd_up ;;
  run) [ -n "${2:-}" ] || { echo "usage: target.sh run <script>" >&2; exit 2; }; cmd_run "$2" ;;
  down) cmd_down ;;
  *) echo "usage: target.sh up|run <script>|down" >&2; exit 2 ;;
esac
