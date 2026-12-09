#!/usr/bin/env bash
# Boot QNX with each QEMU CPU setting in turn and print a Markdown table of what happened.
# Used by the boot-probe workflow to choose defaults that work on every runner CPU.
set -uo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
state="${SETUP_QNX_STATE_DIR:-${RUNNER_TEMP:-/tmp}/setup-qnx}"
mkdir -p "$state"

kvm_cpus="${PROBE_KVM_CPUS:-host,host-phys-bits-limit=39 host,host-phys-bits-limit=40 host max Icelake-Server-noTSX Cascadelake-Server-noTSX Skylake-Server-noTSX-IBRS Haswell-noTSX SandyBridge Nehalem EPYC qemu64}"
tcg_cpus="${PROBE_TCG_CPUS:-max max,la57=off max,avx512f=off Haswell-noTSX Skylake-Client-noTSX-IBRS Nehalem EPYC qemu64}"

echo "Host CPU: $(awk -F': ' '/^model name/ { print $2; exit }' /proc/cpuinfo)"
echo "QEMU: $(qemu-system-x86_64 --version | head -n 1)"
echo
echo "| Acceleration | -cpu | Result |"
echo "|---|---|---|"

try() {
  local mode="$1" cpu="$2" limit="$3" result
  if SETUP_QNX_ACCEL="$mode" SETUP_QNX_QEMU_CPU="$cpu" SETUP_QNX_BOOT_TIMEOUT="$limit" \
      bash "$here/target.sh" up > "$state/probe-up.log" 2>&1; then
    result="boots, SSH answers"
  elif grep -q '^Shutdown\[' "$state/serial.log" 2> /dev/null; then
    result="kernel stops during boot"
  elif grep -q 'Memory fault' "$state/serial.log" 2> /dev/null; then
    result="boots, a service ends with a memory fault, no SSH"
  elif grep -q 'Startup complete' "$state/serial.log" 2> /dev/null; then
    result="boots, no SSH"
  elif [ ! -s "$state/serial.log" ]; then
    result="no output (QEMU did not start or the kernel printed nothing)"
  else
    result="no SSH within ${limit}s"
  fi
  bash "$here/target.sh" down > /dev/null 2>&1
  echo "| $mode | \`$cpu\` | $result |"
}

if [ -w /dev/kvm ]; then
  for cpu in $kvm_cpus; do try kvm "$cpu" 60; done
else
  echo "| kvm | | not available on this runner |"
fi
for cpu in $tcg_cpus; do try tcg "$cpu" 180; done
