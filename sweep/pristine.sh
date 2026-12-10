#!/usr/bin/env bash
# Give each build of the sweep the SDP exactly as it was installed.
#
# QNX's recipes install what they build into the SDP's own target tree, so without this a build
# would see the libraries left by the builds before it. The SDP is kept aside read-only and each
# build gets a throw-away overlay on top of it at the usual path.
#
#   pristine.sh on     mount a fresh overlay at $SETUP_QNX_SDP
#   pristine.sh off    unmount it and discard everything the build wrote there
set -euo pipefail

sdp="${SETUP_QNX_SDP:?the SDP environment is not set}"
base="$sdp.base"
scratch="${RUNNER_TEMP:-/tmp}/sdp-overlay"

case "${1:-}" in
  on)
    if [ ! -d "$base" ]; then
      mv "$sdp" "$base"
      mkdir "$sdp"
    fi
    sudo rm -rf "$scratch"
    mkdir -p "$scratch/upper" "$scratch/work"
    sudo mount -t overlay overlay -o "lowerdir=$base,upperdir=$scratch/upper,workdir=$scratch/work" "$sdp"
    [ -f "$sdp/qnxsdp-env.sh" ] || { echo "::error title=sweep::The SDP overlay is not in place."; exit 1; }
    ;;
  off)
    sudo umount "$sdp" 2> /dev/null || sudo umount -l "$sdp" 2> /dev/null || true
    sudo rm -rf "$scratch"
    ;;
  *) echo "usage: pristine.sh on|off" >&2; exit 2 ;;
esac
