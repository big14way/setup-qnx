# Log excerpts

GitHub shows run pages to everyone but shows job logs only to signed-in users. These are the lines the
README refers to, copied from the logs of the linked runs with timestamps removed and nothing else
changed. Lines not shown are left out, not edited. Signed in, the same lines are in each run's log.

## Fresh install: [run 48533472924](https://github.com/big14way/setup-qnx/actions/runs/48533472924)

SDP 8.0 installed on a GitHub-hosted `ubuntu-24.04` runner with the cache switched off, then QNX booted
and the demo library's tests ran on it. The `Target is up` line is `uname -a` from inside the guest. The
run's first attempt stopped because the runner could not reach QNX's download server; these lines are from
the second attempt. Two earlier fresh installs passed as well: runs
[48303755706](https://github.com/big14way/setup-qnx/actions/runs/48303755706) and [48531281961](https://github.com/big14way/setup-qnx/actions/runs/48531281961).

```
Installing QNX Software Center.
Fetching the licence deployed to this myQNX account.
Installing QNX SDP 8.0. This takes a while on the first run.
SDP installed.
##[notice]QNX SDP 8.0 was installed on this runner from the licence deployed to the myQNX account.
Building the QNX image (test files: 1 MB).
Booting QNX (kvm, CPU model Haswell-noTSX, host CPU GenuineIntel).
Target is up: QNX noname 8.0.0 2026/10/30-09:10:05EDT x86pc x86_64
##[notice]Tests run on this target: QNX noname 8.0.0 2026/10/30-09:10:05EDT x86pc x86_64
Running the tests on QNX.
# running on QNX 8.0.0 x86pc
ok 1 - init with capacity 4
ok 2 - new buffer is empty
ok 3 - write 3 bytes
ok 4 - write stops when full
ok 5 - read returns bytes in order
ok 6 - read from empty returns 0
ok 7 - init rejects bad arguments
ok 8 - 100 writes and reads across the wrap point
ok 9 - start a writer thread
ok 10 - 20000 bytes cross between two threads in order
ok 11 - buffer is empty after the threads finish
1..11
##[notice]11 passed, 0 failed of 11 (TAP)
```

## Restore from the encrypted cache: [run 48533471097](https://github.com/big14way/setup-qnx/actions/runs/48533471097)

```
Cache restored from key: setup-qnx-sdp-800-x86_64-v1
SDP restored from the encrypted cache.
##[notice]QNX SDP 8.0 was restored from the encrypted cache.
Building the QNX image (test files: 1 MB).
Booting QNX (kvm, CPU model Haswell-noTSX, host CPU GenuineIntel).
Target is up: QNX noname 8.0.0 2026/10/30-09:10:05EDT x86pc x86_64
##[notice]Tests run on this target: QNX noname 8.0.0 2026/10/30-09:10:05EDT x86pc x86_64
Running the tests on QNX.
# running on QNX 8.0.0 x86pc
ok 1 - init with capacity 4
ok 2 - new buffer is empty
ok 3 - write 3 bytes
ok 4 - write stops when full
ok 5 - read returns bytes in order
ok 6 - read from empty returns 0
ok 7 - init rejects bad arguments
ok 8 - 100 writes and reads across the wrap point
ok 9 - start a writer thread
ok 10 - 20000 bytes cross between two threads in order
ok 11 - buffer is empty after the threads finish
1..11
##[notice]11 passed, 0 failed of 11 (TAP)
```

## A test that fails only on QNX: [run 48533501805](https://github.com/big14way/setup-qnx/actions/runs/48533501805) on [pull request #1](https://github.com/big14way/setup-qnx/pull/1)

```
##[notice]QNX SDP 8.0 was restored from the encrypted cache.
Building the QNX image (test files: 1 MB).
Booting QNX (kvm, CPU model Haswell-noTSX, host CPU GenuineIntel).
Target is up: QNX noname 8.0.0 2026/10/30-09:10:05EDT x86pc x86_64
##[notice]Tests run on this target: QNX noname 8.0.0 2026/10/30-09:10:05EDT x86pc x86_64
Running the tests on QNX.
# running on QNX 8.0.0 x86pc
ok 1 - init with capacity 4
ok 2 - new buffer is empty
ok 3 - write 3 bytes
ok 4 - write stops when full
ok 5 - read returns bytes in order
ok 6 - read from empty returns 0
ok 7 - init rejects bad arguments
ok 8 - 100 writes and reads across the wrap point
# RAND_MAX is 32767 here
ok 9 - 200 random-sized chunks pass through intact
not ok 10 - the random chunks include large ones (over 40000 bytes)
ok 11 - start a writer thread
ok 12 - 20000 bytes cross between two threads in order
ok 13 - buffer is empty after the threads finish
1..13
##[error]12 passed, 1 failed of 13 (TAP). Failed: the random chunks include large ones (over 40000 bytes)
```

## Eight libraries: [run 48503325095](https://github.com/big14way/setup-qnx/actions/runs/48503325095)

For each job: the target line, the test plan, the tests that failed, and the count the action reported.

**libyaml**

```
Target is up: QNX noname 8.0.0 2026/10/30-09:10:05EDT x86pc x86_64
1..3
##[notice]3 passed, 0 failed of 3 (TAP)
```

**zlib**

```
Target is up: QNX noname 8.0.0 2026/10/30-09:10:05EDT x86pc x86_64
1..16
##[notice]4 passed, 0 failed, 12 skipped of 16 (TAP)
```

**tinyxml2**

```
Target is up: QNX noname 8.0.0 2026/10/30-09:10:05EDT x86pc x86_64
1..1
##[notice]1 passed, 0 failed of 1 (TAP)
```

**libexpat**

```
Target is up: QNX noname 8.0.0 2026/10/30-09:10:05EDT x86pc x86_64
100%: Checks: 5688, Failed: 0
##[notice]5688 passed, 0 failed of 5688 (Check)
```

**cJSON**

```
Target is up: QNX noname 8.0.0 2026/10/30-09:10:05EDT x86pc x86_64
1..22
not ok 14 - misc_tests
#   exit status 139 (ended by signal 11)
##[error]21 passed, 1 failed of 22 (TAP). Failed: misc_tests
```

**jansson**

```
Target is up: QNX noname 8.0.0 2026/10/30-09:10:05EDT x86pc x86_64
1..218
not ok 63 - valid__real-exponent
#   exit status 1
not ok 64 - valid__real-exponent__strip
#   exit status 1
not ok 71 - valid__real-subnormal-number
#   exit status 1
not ok 72 - valid__real-subnormal-number__strip
#   exit status 1
##[error]214 passed, 4 failed of 218 (TAP). Failed: valid__real-exponent, valid__real-exponent__strip, valid__real-subnormal-number, valid__real-subnormal-number__strip
```

**pugixml**

```
Target is up: QNX noname 8.0.0 2026/10/30-09:10:05EDT x86pc x86_64
1..1
not ok 1 - pugixml::test
#   exit status 7
#   FAILURE: 7 out of 989 tests failed.
##[error]0 passed, 1 failed of 1 (TAP). Failed: pugixml::test
```

**googletest**

```
Target is up: QNX noname 8.0.0 2026/10/30-09:10:05EDT x86pc x86_64
1..63
not ok 19 - googletest-death-test-test
#   exit status 134 (ended by signal 6)
not ok 28 - googletest-port-test
#   exit status 1
not ok 33 - gtest_repeat_test
#   exit status 134 (ended by signal 6)
##[error]42 passed, 3 failed, 18 skipped of 63 (TAP). Failed: googletest-death-test-test, googletest-port-test, gtest_repeat_test
```

## Which QEMU CPU settings boot: [run 48288651830](https://github.com/big14way/setup-qnx/actions/runs/48288651830)

Six runners, three host CPU types (2 × AMD EPYC 7763 64-Core Processor, 1 × AMD EPYC 9V74 80-Core Processor, 3 × Intel(R) Xeon(R) 6975P-C). Runners with the same
CPU gave the same result for every setting.

| Accelerator | `-cpu` | AMD EPYC 7763 64-Core Processor | AMD EPYC 9V74 80-Core Processor | Intel(R) Xeon(R) 6975P-C |
|---|---|---|---|---|
| kvm | `host,host-phys-bits-limit=39` | boots, SSH answers | boots, SSH answers | kernel stops during boot |
| kvm | `host,host-phys-bits-limit=40` | boots, SSH answers | boots, SSH answers | kernel stops during boot |
| kvm | `host` | boots, SSH answers | boots, SSH answers | kernel stops during boot |
| kvm | `max` | boots, SSH answers | boots, SSH answers | kernel stops during boot |
| kvm | `Icelake-Server-noTSX` | boots, SSH answers | boots, SSH answers | boots, SSH answers |
| kvm | `Cascadelake-Server-noTSX` | boots, SSH answers | boots, SSH answers | boots, SSH answers |
| kvm | `Skylake-Server-noTSX-IBRS` | boots, SSH answers | boots, SSH answers | boots, SSH answers |
| kvm | `Haswell-noTSX` | boots, SSH answers | boots, SSH answers | boots, SSH answers |
| kvm | `SandyBridge` | no SSH within 60s | no SSH within 60s | no SSH within 60s |
| kvm | `Nehalem` | no output (QEMU did not start or the kernel printed nothing) | no output (QEMU did not start or the kernel printed nothing) | no output (QEMU did not start or the kernel printed nothing) |
| kvm | `EPYC` | boots, SSH answers | boots, SSH answers | boots, SSH answers |
| kvm | `qemu64` | no output (QEMU did not start or the kernel printed nothing) | no output (QEMU did not start or the kernel printed nothing) | no output (QEMU did not start or the kernel printed nothing) |
| tcg | `max` | boots, a service ends with a memory fault, no SSH | boots, a service ends with a memory fault, no SSH | boots, a service ends with a memory fault, no SSH |
| tcg | `max,la57=off` | boots, a service ends with a memory fault, no SSH | boots, a service ends with a memory fault, no SSH | boots, a service ends with a memory fault, no SSH |
| tcg | `max,avx512f=off` | boots, a service ends with a memory fault, no SSH | boots, a service ends with a memory fault, no SSH | boots, a service ends with a memory fault, no SSH |
| tcg | `Haswell-noTSX` | boots, a service ends with a memory fault, no SSH | boots, a service ends with a memory fault, no SSH | boots, a service ends with a memory fault, no SSH |
| tcg | `Skylake-Client-noTSX-IBRS` | boots, a service ends with a memory fault, no SSH | boots, a service ends with a memory fault, no SSH | boots, a service ends with a memory fault, no SSH |
| tcg | `Nehalem` | no output (QEMU did not start or the kernel printed nothing) | no output (QEMU did not start or the kernel printed nothing) | no output (QEMU did not start or the kernel printed nothing) |
| tcg | `EPYC` | boots, a service ends with a memory fault, no SSH | boots, a service ends with a memory fault, no SSH | boots, a service ends with a memory fault, no SSH |
| tcg | `qemu64` | no output (QEMU did not start or the kernel printed nothing) | no output (QEMU did not start or the kernel printed nothing) | no output (QEMU did not start or the kernel printed nothing) |

## The sweep: [run 48502786602](https://github.com/big14way/setup-qnx/actions/runs/48502786602)

[sweep-results.json](sweep-results.json) is the run's `sweep-results` artifact with the build durations
removed; [sweep-results.md](sweep-results.md) is `python3 sweep/report.py` on that file. The last lines of
every build's output are in the run's log under `--- last lines of the build output of <port> [pinned|head] ---`.
