#!/usr/bin/env bash
# Runs scripts/sdp.sh and scripts/target.sh end to end against stand-ins for curl, the QNX
# installer, mkqnximage, QEMU and SSH. It checks the scripts' own logic: the skip path, the encrypted
# cache, that no secret is printed, file copying and exit codes. It cannot check QNX itself.
set -uo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'pkill -P $$ sleep 2> /dev/null; rm -rf "$tmp"' EXIT
stubs="$tmp/stubs"
mkdir -p "$stubs" && cp "$root"/tests/stubs/* "$stubs/"
command -v timeout > /dev/null || { printf '#!/usr/bin/env bash\nshift\nexec "$@"\n' > "$stubs/timeout"; chmod +x "$stubs/timeout"; }

export HOME="$tmp/home" RUNNER_TEMP="$tmp/runner" STUB_LOG="$tmp/stub.log" STUB_TARGET_HOME="$tmp/qnx-home"
export PATH="$stubs:$PATH"
mkdir -p "$HOME" "$RUNNER_TEMP"
state="$RUNNER_TEMP/setup-qnx"
password='pw-S3cret-value'
key='KEY-1234-ABCD-5678'
passphrase='cache-pass-0123456789'
failures=0

ok()   { printf 'ok   %s\n' "$1"; }
bad()  { printf 'FAIL %s\n' "$1"; failures=$((failures + 1)); }
check() { if eval "$2"; then ok "$1"; else bad "$1"; fi; }
outputs() { export GITHUB_OUTPUT="$tmp/out.$1" GITHUB_ENV="$tmp/env.$1" GITHUB_PATH="$tmp/path.$1"; : > "$GITHUB_OUTPUT"; : > "$GITHUB_ENV"; : > "$GITHUB_PATH"; }

# --- check ---
outputs check1
out="$(env -u MYQNX_PASSWORD MYQNX_USER=a QNX_CACHE_PASSPHRASE=p bash "$root/scripts/sdp.sh" check 2>&1)"; status=$?
check "check: missing secret skips without failing" '[ $status -eq 0 ] && grep -q "^skipped=true$" "$GITHUB_OUTPUT" && [[ "$out" == *"::notice"* ]]'

outputs check2
out="$(MYQNX_USER=a MYQNX_PASSWORD=b QNX_LICENSE_KEY=k QNX_CACHE_PASSPHRASE=p ACCEPT_QNX_LICENSE=false bash "$root/scripts/sdp.sh" check 2>&1)"; status=$?
check "check: licence not accepted fails" '[ $status -ne 0 ] && [[ "$out" == *"accept-qnx-license"* ]]'

export MYQNX_USER='dev@example.com' MYQNX_PASSWORD="$password" QNX_LICENSE_KEY="$key" QNX_CACHE_PASSPHRASE="$passphrase" ACCEPT_QNX_LICENSE=true
outputs check3
bash "$root/scripts/sdp.sh" check > /dev/null 2>&1
check "check: everything present continues" 'grep -q "^skipped=false$" "$GITHUB_OUTPUT"'

# --- unpack with no cache ---
outputs unpack0
bash "$root/scripts/sdp.sh" unpack > /dev/null 2>&1
check "unpack: no cache file means not restored" 'grep -q "^restored=false$" "$GITHUB_OUTPUT"'

# --- install ---
outputs install
out="$(STUB_LOGIN=bad bash "$root/scripts/sdp.sh" install 2>&1)"; status=$?
check "install: a rejected email or password is reported as such" '[ $status -ne 0 ] && [[ "$out" == *"rejected the email or password"* ]] && [ ! -e "$state/login.html" ]'

out="$(STUB_DOWNLOAD=html bash "$root/scripts/sdp.sh" install 2>&1)"; status=$?
check "install: a web page instead of the installer is reported" '[ $status -ne 0 ] && [[ "$out" == *"web page"* ]]'

log="$(bash "$root/scripts/sdp.sh" install 2>&1)"; status=$?
check "install: succeeds with the stand-in installer" '[ $status -eq 0 ] && [ -f "$HOME/qnx800/qnxsdp-env.sh" ]'
check "install: licence key and baseline were passed to the installer" 'grep -q -- "-syncLicenseKeys .* -addLicenseKey $key" "$STUB_LOG" && grep -q -- "-installBaseline com.qnx.qnx800 -destination $HOME/qnx800" "$STUB_LOG"'

rm -rf "$HOME/qnx800" "$HOME/.qnx"; : > "$STUB_LOG"
outputs nokey
env -u QNX_LICENSE_KEY bash "$root/scripts/sdp.sh" check > /dev/null 2>&1
nokey="$(env -u QNX_LICENSE_KEY bash "$root/scripts/sdp.sh" install 2>&1)"; status=$?
check "install: without a licence key the licence is fetched from the account" '[ $status -eq 0 ] && grep -q "^skipped=false$" "$GITHUB_OUTPUT" && grep -q -- "-syncLicenseKeys .* -activateAll" "$STUB_LOG" && ! grep -q -- "-addLicenseKey" "$STUB_LOG" && [ -f "$HOME/.qnx/license/licenses" ]'
check "install: Software Center and the cookie jar are removed" '[ ! -e "$HOME/qnx" ] && [ ! -e "$state/myqnx.cookies" ] && [ ! -e "$state/qnx-setup.run" ]'

# --- pack / unpack ---
log="$log$(bash "$root/scripts/sdp.sh" pack 2>&1)"; status=$?
check "pack: writes the cache file and its checksum" '[ $status -eq 0 ] && [ -s "$state/sdp.tar.zst.enc" ] && [ -s "$state/sdp.tar.zst.enc.mac" ]'
check "pack: the cache file is not readable without the passphrase" '! grep -aq "sdp file" "$state/sdp.tar.zst.enc" && ! zstd -t -q "$state/sdp.tar.zst.enc" 2> /dev/null'
check "pack: the sign-in cookie is not cached" '[ ! -e "$HOME/.qnx/myqnxcookies.auth" ]'
cp "$state/sdp.tar.zst.enc" "$tmp/good.enc"; cp "$state/sdp.tar.zst.enc.mac" "$tmp/good.mac"

rm -rf "$HOME/qnx800" "$HOME/.qnx"
outputs unpack1
log="$log$(bash "$root/scripts/sdp.sh" unpack 2>&1)"
check "unpack: restores the SDP and the licence" 'grep -q "^restored=true$" "$GITHUB_OUTPUT" && [ "$(cat "$HOME/qnx800/target/qnx/marker")" = "sdp file" ] && [ -f "$HOME/.qnx/license/licenses" ]'
check "unpack: the encrypted file is removed after use" '[ ! -e "$state/sdp.tar.zst.enc" ]'

rm -rf "$HOME/qnx800" "$HOME/.qnx"
cp "$tmp/good.enc" "$state/sdp.tar.zst.enc"; cp "$tmp/good.mac" "$state/sdp.tar.zst.enc.mac"
printf 'x' | dd of="$state/sdp.tar.zst.enc" bs=1 seek=40 conv=notrunc 2> /dev/null
outputs unpack2
bash "$root/scripts/sdp.sh" unpack > /dev/null 2>&1; status=$?
check "unpack: a changed cache file is refused, not unpacked" '[ $status -eq 0 ] && grep -q "^restored=false$" "$GITHUB_OUTPUT" && [ ! -e "$HOME/qnx800" ]'

cp "$tmp/good.enc" "$state/sdp.tar.zst.enc"; cp "$tmp/good.mac" "$state/sdp.tar.zst.enc.mac"
outputs unpack3
QNX_CACHE_PASSPHRASE=another bash "$root/scripts/sdp.sh" unpack > /dev/null 2>&1
check "unpack: a different passphrase is refused" 'grep -q "^restored=false$" "$GITHUB_OUTPUT" && [ ! -e "$HOME/qnx800" ]'

cp "$tmp/good.enc" "$state/sdp.tar.zst.enc"; cp "$tmp/good.mac" "$state/sdp.tar.zst.enc.mac"
bash "$root/scripts/sdp.sh" unpack > /dev/null 2>&1

# --- env ---
outputs env
log="$log$(SETUP_QNX_ARCH=x86_64 SETUP_QNX_TOOLCHAIN=/t/qnx800.cmake bash "$root/scripts/sdp.sh" env 2>&1)"; status=$?
check "env: exports the SDP location and tool path" '[ $status -eq 0 ] && grep -q "^SETUP_QNX_SDP=$HOME/qnx800$" "$GITHUB_ENV" && grep -q "^QNX_TARGET=$HOME/qnx800/target/qnx$" "$GITHUB_ENV" && grep -q "^$HOME/qnx800/host/usr/bin$" "$GITHUB_PATH"'

printf 'line one\nActivation failed for key ABCD-EF12-3456-7890 password %s key %s\n' "$password" "$key" > "$tmp/fail.log"
sed -n '/^say()/p; /^show_log()/,/^}/p' "$root/scripts/sdp.sh" > "$tmp/show_log.sh"
shown="$(bash -c 'source "$1"; show_log "$2"' _ "$tmp/show_log.sh" "$tmp/fail.log")"
check "a failed step shows the installer output with secrets and keys hidden" '[[ "$shown" == *"Activation failed"* ]] && [[ "$shown" != *"$password"* ]] && [[ "$shown" != *"$key"* ]] && [[ "$shown" != *"ABCD-EF12"* ]]'

check "no secret is printed by any step" '[[ "$log" != *"$password"* ]] && [[ "$log" != *"$key"* ]] && [[ "$log" != *"$passphrase"* ]]'
check "no secret is left in the state directory" '! grep -rqa -e "$password" -e "$key" -e "$passphrase" "$state" 2> /dev/null'

# --- target ---
export SETUP_QNX_SDP="$HOME/qnx800"
outputs up
out="$(SETUP_QNX_BOOT_TIMEOUT=20 bash "$root/scripts/target.sh" up 2>&1)"; status=$?
check "up: builds the image and boots" '[ $status -eq 0 ] && grep -q "^target-uname=" "$GITHUB_OUTPUT" && grep -q -- "--type=qemu --arch=x86_64 --build" "$STUB_LOG"'
check "up: SSH is forwarded on localhost only" 'grep -q "hostfwd=tcp:127.0.0.1:5500-:22" "$STUB_LOG"'

bash "$root/scripts/target.sh" down
: > "$STUB_LOG"; touch "$tmp/kvm"; rm -f "$STUB_TARGET_HOME/.booted"
outputs up-kvm
out="$(SETUP_QNX_KVM_DEVICE="$tmp/kvm" SETUP_QNX_BOOT_TIMEOUT=20 bash "$root/scripts/target.sh" up 2>&1)"; status=$?
check "up: with KVM a fixed CPU model is used" '[ $status -eq 0 ] && grep -q -- "-enable-kvm -cpu Haswell-noTSX" "$STUB_LOG" && grep -q "^acceleration=kvm$" "$GITHUB_OUTPUT"'

bash "$root/scripts/target.sh" down
: > "$STUB_LOG"; rm -f "$STUB_TARGET_HOME/.booted"
outputs up-second
out="$(STUB_KERNEL_STOPS_ON=Haswell-noTSX SETUP_QNX_KVM_DEVICE="$tmp/kvm" SETUP_QNX_BOOT_TIMEOUT=20 bash "$root/scripts/target.sh" up 2>&1)"; status=$?
check "up: when the kernel stops at boot, the next CPU model is tried" '[ $status -eq 0 ] && [ "$(grep -c -- "-kernel" "$STUB_LOG")" -eq 2 ] && grep -q -- "-enable-kvm -cpu host" "$STUB_LOG"'

bash "$root/scripts/target.sh" down
: > "$STUB_LOG"; rm -f "$STUB_TARGET_HOME/.booted"
outputs up-chosen
out="$(SETUP_QNX_QEMU_CPU=EPYC SETUP_QNX_KVM_DEVICE="$tmp/kvm" SETUP_QNX_BOOT_TIMEOUT=20 bash "$root/scripts/target.sh" up 2>&1)"; status=$?
check "up: a chosen CPU model is the only one tried" '[ $status -eq 0 ] && [ "$(grep -c -- "-kernel" "$STUB_LOG")" -eq 1 ] && grep -q -- "-enable-kvm -cpu EPYC" "$STUB_LOG"'

bash "$root/scripts/target.sh" down
: > "$STUB_LOG"; rm -f "$STUB_TARGET_HOME/.booted"
mkdir -p "$tmp/big" && dd if=/dev/zero of="$tmp/big/tests.bin" bs=1048576 count=70 2> /dev/null
outputs up-big
out="$(SETUP_QNX_FILES="$tmp/big" SETUP_QNX_BOOT_TIMEOUT=20 bash "$root/scripts/target.sh" up 2>&1)"; status=$?
check "up: the data partition is sized for large test files" '[ $status -eq 0 ] && grep -q -- "--build --data-size=[0-9]* --data-inodes=" "$STUB_LOG"'
bash "$root/scripts/target.sh" down
: > "$STUB_LOG"; rm -f "$STUB_TARGET_HOME/.booted"
out="$(SETUP_QNX_FILES="$tmp/big" SETUP_QNX_IMAGE_OPTIONS="--data-size=900" SETUP_QNX_BOOT_TIMEOUT=20 bash "$root/scripts/target.sh" up 2>&1)"; status=$?
check "up: a data size chosen by the caller is kept" '[ $status -eq 0 ] && grep -q -- "--build --data-size=900$" "$STUB_LOG"'
rm -rf "$tmp/big"

work="$tmp/project"; mkdir -p "$work/build/lib"
printf '#!/bin/sh\necho "1..2"; echo "ok 1 - a"; echo "ok 2 - b"\n' > "$work/build/test_a"; chmod +x "$work/build/test_a"
echo lib > "$work/build/lib/libdemo.so"
printf './test_a\nls lib\n' > "$tmp/test.sh"
outputs run1
out="$(cd "$work" && SETUP_QNX_FILES=$'build/test_a\nbuild/lib' bash "$root/scripts/target.sh" run "$tmp/test.sh" 2>&1)"; status=$?
check "run: copies files, runs the script on the target, exit code 0" '[ $status -eq 0 ] && grep -q "^test-exit-code=0$" "$GITHUB_OUTPUT" && grep -q "ok 2 - b" "$state/test.log" && grep -q "libdemo.so" "$state/test.log"'

printf './test_a\nexit 3\n' > "$tmp/test.sh"
outputs run2
(cd "$work" && SETUP_QNX_FILES='build/test_a' bash "$root/scripts/target.sh" run "$tmp/test.sh" > /dev/null 2>&1)
check "run: a failing script reports its exit code" 'grep -q "^test-exit-code=3$" "$GITHUB_OUTPUT"'

outputs run3
out="$(cd "$work" && SETUP_QNX_FILES='build/missing' bash "$root/scripts/target.sh" run "$tmp/test.sh" 2>&1)"; status=$?
check "run: a missing file is an error" '[ $status -ne 0 ] && [[ "$out" == *"does not exist"* ]]'

mkdir -p "$work/build/CMakeFiles" "$work/tests/data"
echo obj > "$work/build/main.o"; echo cache > "$work/build/CMakeFiles/x"; echo in > "$work/tests/data/in.txt"
printf 'ls ws/build ws/tests/data\n' > "$tmp/test.sh"
outputs run4
(cd "$work" && SETUP_QNX_TREE="$work" SETUP_QNX_FILES=$'build\ntests/data' bash "$root/scripts/target.sh" run "$tmp/test.sh" > /dev/null 2>&1)
check "run (ctest mode): paths keep their place under the workspace, build leftovers stay behind" 'grep -q "^test-exit-code=0$" "$GITHUB_OUTPUT" && grep -q "test_a" "$state/test.log" && grep -q "in.txt" "$state/test.log" && ! grep -q -e "main.o" -e "CMakeFiles" "$state/test.log"'

outputs run5
out="$(cd "$work" && SETUP_QNX_TREE="$work" SETUP_QNX_FILES="$tmp" bash "$root/scripts/target.sh" run "$tmp/test.sh" 2>&1)"; status=$?
check "run (ctest mode): a path outside the workspace is an error" '[ $status -ne 0 ] && [[ "$out" == *"outside the workspace"* ]]'

pid="$(cat "$state/qemu.pid")"
bash "$root/scripts/target.sh" down
check "down: stops the target and removes the image" '! kill -0 "$pid" 2> /dev/null && [ ! -e "$state/target" ]'

# --- cleanup ---
bash "$root/scripts/sdp.sh" cleanup > /dev/null
check "cleanup: removes the SDP, the licence and the state" '[ ! -e "$HOME/qnx800" ] && [ ! -e "$HOME/.qnx" ] && [ ! -e "$state" ]'

echo
if [ "$failures" -eq 0 ]; then echo "all script checks passed"; else echo "$failures script check(s) failed"; exit 1; fi
