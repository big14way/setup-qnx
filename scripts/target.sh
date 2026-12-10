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
KVM_DEVICE="${SETUP_QNX_KVM_DEVICE:-/dev/kvm}"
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

# Size in MB of the paths listed in $SETUP_QNX_FILES, as they are on the runner.
files_megabytes() {
  local total=0 item path size
  while IFS= read -r item; do
    [ -n "$item" ] || continue
    # shellcheck disable=SC2086
    for path in $item; do
      [ -e "$path" ] || continue
      size="$(du -sm "$path" 2> /dev/null | cut -f1)"
      total=$((total + ${size:-0}))
    done
  done <<< "${SETUP_QNX_FILES:-}"
  printf '%s\n' "$total"
}

cmd_up() {
  [ "$ARCH" = "x86_64" ] || fail "Only x86_64 targets are supported in this version."
  [ -n "${SETUP_QNX_SDP:-}" ] || fail "The SDP environment is not set. Run the setup step first."
  # Give the target's data partition room for the files that will be copied to it, unless the
  # caller already chose a size. Measured here, while the paths still resolve from the workspace.
  local options="${SETUP_QNX_IMAGE_OPTIONS:-}" megabytes
  megabytes="$(files_megabytes)"
  if [ "$megabytes" -gt 64 ] && [[ "$options" != *--data-size* ]]; then
    options="$options --data-size=$((megabytes * 2 + 256))"
    [[ "$options" == *--data-inodes* ]] || options="$options --data-inodes=100000"
  fi
  mkdir -p "$TARGET_DIR"
  cd "$TARGET_DIR"

  say "Building the QNX image${megabytes:+ (test files: ${megabytes} MB)}."
  # shellcheck disable=SC1091,SC2086
  ( set +u; source "$SETUP_QNX_SDP/qnxsdp-env.sh" > /dev/null
    mkqnximage --type=qemu --arch="$ARCH" --build $options > "$STATE_DIR/mkqnximage.log" 2>&1 ) \
    || { tail -n 30 "$STATE_DIR/mkqnximage.log"; fail "mkqnximage could not build the image."; }
  if [ ! -f output/ifs.bin ] || [ ! -f output/disk-qemu.vmdk ]; then
    fail "mkqnximage did not produce a bootable image."
  fi

  # Each attempt is "<acceleration> <QEMU CPU model>".
  local attempts=() attempt mode cpu booted=""
  if [ "${SETUP_QNX_ACCEL:-auto}" != "tcg" ] && [ -w "$KVM_DEVICE" ]; then
    if [ -n "${SETUP_QNX_QEMU_CPU:-}" ]; then
      attempts=("kvm $SETUP_QNX_QEMU_CPU")
    else
      # A fixed CPU model: QNX then sees the same CPU on every runner. Passing the host CPU through
      # stops the kernel at boot on some hosted runners (seen on Intel Xeon 6975P-C), so it is only
      # the second try.
      attempts=("kvm Haswell-noTSX" "kvm host")
    fi
  else
    warn "KVM is not in use on this runner. QNX runs under software emulation, which is much slower and may not get as far as SSH."
    attempts=("tcg ${SETUP_QNX_QEMU_CPU:-max}")
  fi

  for attempt in "${attempts[@]}"; do
    mode="${attempt%% *}" cpu="${attempt#* }"
    say "Booting QNX ($mode, CPU model $cpu, host CPU $(host_cpu_vendor))."
    if boot "$mode" "$cpu"; then booted="$mode"; break; fi
    stop_qemu
  done
  if [ -z "$booted" ]; then
    tail -n 30 "$STATE_DIR/serial.log" 2> /dev/null || true
    fail "QNX did not answer on SSH within ${BOOT_TIMEOUT}s."
  fi
  output acceleration "$booted"

  local uname
  uname="$(on_target uname -a)"
  say "Target is up: $uname"
  notice "Tests run on this target: $uname"
  output target-uname "$uname"
}

host_cpu_vendor() { awk -F': ' '/^vendor_id/ { print $2; exit }' /proc/cpuinfo 2> /dev/null || true; }

stop_qemu() {
  if [ -f "$STATE_DIR/qemu.pid" ]; then
    kill "$(cat "$STATE_DIR/qemu.pid")" 2> /dev/null || true
    rm -f "$STATE_DIR/qemu.pid"
  fi
}

# boot <kvm|tcg> <cpu model>: start QEMU and wait for SSH. Returns 1 if the target does not come up.
boot() {
  local cpu=(-cpu "$2")
  [ "$1" != "kvm" ] || cpu=(-enable-kvm -cpu "$2")
  : > "$STATE_DIR/serial.log"
  qemu-system-x86_64 -smp "$CPUS" "${cpu[@]}" -m "$MEMORY" \
    -drive file=output/disk-qemu.vmdk,if=ide,id=drv0 \
    -netdev "user,id=net0,hostfwd=tcp:127.0.0.1:$PORT-:22" -device virtio-net-pci,netdev=net0 \
    -kernel output/ifs.bin \
    -object rng-random,filename=/dev/urandom,id=rng0 -device virtio-rng-pci,rng=rng0 \
    -monitor none -display none -serial "file:$STATE_DIR/serial.log" \
    -pidfile "$STATE_DIR/qemu.pid" -daemonize || return 1

  local started=$SECONDS
  until on_target true 2> /dev/null; do
    [ $((SECONDS - started)) -lt "$BOOT_TIMEOUT" ] || return 1
    kill -0 "$(cat "$STATE_DIR/qemu.pid" 2> /dev/null)" 2> /dev/null || return 1
    # The kernel prints a "Shutdown[...]" line when it stops during boot.
    ! grep -q '^Shutdown\[' "$STATE_DIR/serial.log" 2> /dev/null || return 1
    sleep 2
  done
}

# CTest mode: copy the listed paths to work/ws on the target, each at its place under the workspace
# ($SETUP_QNX_TREE), so the paths CTest recorded still fit. Build leftovers are left out.
copy_tree() {
  local stage="$STATE_DIR/stage" root item path rel status
  root="$(cd "$SETUP_QNX_TREE" && pwd -P)"
  rm -rf "$stage"
  mkdir -p "$stage/ws"
  while IFS= read -r item; do
    [ -n "$item" ] || continue
    # shellcheck disable=SC2086
    for path in $item; do
      [ -e "$path" ] || fail "files: '$path' does not exist on the runner."
      rel="$(python3 -c 'import os, sys; print(os.path.relpath(os.path.realpath(sys.argv[1]), sys.argv[2]))' "$path" "$root")"
      case "$rel" in ..*) fail "files: '$path' is outside the workspace." ;; esac
      status=0
      ( cd "$root" && rsync -a --copy-links --relative --exclude CMakeFiles --exclude '*.o' --exclude '*.obj' \
          --exclude '*.a' --exclude .git "./$rel" "$stage/ws/" ) > /dev/null 2>&1 || status=$?
      [ "$status" -eq 0 ] || [ "$status" -eq 23 ] || fail "Could not prepare '$path' for the target."
    done
  done <<< "${SETUP_QNX_FILES:-}"
  if ! to_target "$stage/ws" "$TARGET_USER@localhost:work/" > "$STATE_DIR/copy.log" 2>&1; then
    tail -n 5 "$STATE_DIR/copy.log"
    say "Test files: $(du -sm "$stage/ws" | cut -f1) MB. Space on the target:"
    on_target "df -k work" || true
    fail "Could not copy the test files to the target. If it is out of space, give it more with image-options, for example --data-size=2000 (MB)."
  fi
  rm -rf "$stage"
}

cmd_run() {
  local script="$1" log="$STATE_DIR/test.log" status=0
  on_target "mkdir -p work/lib work/bin"
  if [ -n "${SETUP_QNX_TREE:-}" ]; then
    copy_tree
  elif [ -n "${SETUP_QNX_FILES:-}" ]; then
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
  stop_qemu
  rm -rf "$TARGET_DIR"
}

case "${1:-}" in
  up) cmd_up ;;
  run) [ -n "${2:-}" ] || { echo "usage: target.sh run <script>" >&2; exit 2; }; cmd_run "$2" ;;
  down) cmd_down ;;
  *) echo "usage: target.sh up|run <script>|down" >&2; exit 2 ;;
esac
