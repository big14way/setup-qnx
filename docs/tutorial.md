# Tutorial: run a C library's tests on QNX 8.0 from GitHub Actions

By the end you will have a pull request check that cross-compiles a small C library with `qcc`, boots
QNX 8.0 in QEMU on a GitHub-hosted runner, runs the library's tests on it, and fails with the test's
name when something behaves differently on QNX. The last step shows a real case of that: a test that
passes on Linux and fails on QNX because `RAND_MAX` is smaller there.

What is used: QNX SDP 8.0 (QNX Everywhere licence), toolchain `qcc -Vgcc_ntox86_64`, target QNX 8.0
x86-64 in QEMU with KVM, runner `ubuntu-24.04`, and the `big14way/setup-qnx` action.

You need a GitHub repository you can add secrets to, and about twenty minutes. Nothing is installed on
your own machine.

## 1. Get a QNX Everywhere licence

1. Create a myQNX account at <https://www.qnx.com/account/login.html>.
2. Request the free non-commercial licence at <https://www.qnx.com/products/everywhere/>.
3. When it appears in the [myQNX licence manager](https://www.qnx.com/account/dashboard/), accept it
   and deploy it to your own account. Its status should read "Deployed".

One deployed licence is enough. You do not need to copy a licence key anywhere: the action asks QNX
Software Center to fetch the licences registered to the account.

## 2. Add three secrets to the repository

In the repository: Settings, Secrets and variables, Actions, New repository secret.

| Name | Value |
|---|---|
| `MYQNX_USER` | the email of your myQNX account |
| `MYQNX_PASSWORD` | its password |
| `QNX_CACHE_PASSPHRASE` | any long random string, for example the output of `openssl rand -hex 32` |

The passphrase encrypts the copy of the SDP that the action keeps in the repository's Actions cache.
Without it nobody can read that copy, which matters because the SDP may not be redistributed.

## 3. A library and its tests

This tutorial uses the demo library in this repository, [`examples/ringbuf`](../examples/ringbuf): a
byte ring buffer in one C file, with a test program that prints
[TAP](https://testanything.org/) (`ok 1 - ...`, `not ok 2 - ...`). Any test program whose exit status is
non-zero on failure works; TAP, GoogleTest, CTest, Unity and Check output is also counted per test.

Its Makefile takes the compiler from `CC`, so the same file builds natively and for QNX:

```make
CC ?= cc
CFLAGS ?= -O2 -Wall -Wextra

test_ringbuf: ringbuf.c test_ringbuf.c ringbuf.h
	$(CC) $(CFLAGS) -o $@ ringbuf.c test_ringbuf.c
```

## 4. The workflow

Create `.github/workflows/qnx.yml`:

```yaml
name: qnx
on:
  push:
    branches: [main]
  pull_request:

jobs:
  qnx:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
      - uses: big14way/setup-qnx@main
        with:
          myqnx-user: ${{ secrets.MYQNX_USER }}
          myqnx-password: ${{ secrets.MYQNX_PASSWORD }}
          cache-passphrase: ${{ secrets.QNX_CACHE_PASSPHRASE }}
          accept-qnx-license: true
          build: make -C examples/ringbuf CC="qcc -Vgcc_ntox86_64" test_ringbuf
          files: examples/ringbuf/test_ringbuf
          test: ./test_ringbuf
```

What each input does:

- `accept-qnx-license: true` says that you accept the QNX licence terms for your account. The install
  does not run without it.
- `build` runs on the runner, after the action has put the SDP on `PATH`. `qcc -Vgcc_ntox86_64` is the
  SDP's compiler driver for x86-64 QNX targets.
- `files` lists what to copy to the QNX target: here the one test binary. Folders and globs work.
- `test` is a shell script that runs on the target, in the folder the files were copied to.

A CMake project is shorter still. Configure with the toolchain file the action provides and name the
build directory; the action then runs every test CTest knows about on the target, one result per test:

```yaml
          build: |
            cmake -B build -DCMAKE_TOOLCHAIN_FILE=$SETUP_QNX_TOOLCHAIN -DBUILD_TESTING=ON
            cmake --build build -j 4
          ctest: build
```

## 5. The first run

Push the workflow. The first run has no cached SDP, so the log shows the whole path:

```
Installing QNX Software Center.
Fetching the licence deployed to this myQNX account.
Installing QNX SDP 8.0. This takes a while on the first run.
SDP installed.
Building the QNX image (test files: 1 MB).
Booting QNX (kvm, CPU model Haswell-noTSX, host CPU GenuineIntel).
Target is up: QNX noname 8.0.0 2026/10/30-09:10:05EDT x86pc x86_64
Running the tests on QNX.
# running on QNX 8.0.0 x86pc
ok 1 - init with capacity 4
...
ok 11 - buffer is empty after the threads finish
1..11
```

Those lines are from [this run](https://github.com/big14way/setup-qnx/actions/runs/48533472924). The
`Target is up` line is `uname -a` from inside the guest, and the first TAP line is printed by the test
program itself from `uname()`, so you can see that the tests ran on QNX and not on the runner.

Later runs print `SDP restored from the encrypted cache.` instead of the install lines.

If the run stops early:

| Message | What to do |
|---|---|
| `myQNX rejected the email or password.` | Re-enter the `MYQNX_USER` and `MYQNX_PASSWORD` secrets. |
| `No licence could be activated for this myQNX account.` | Deploy the licence to the account (step 1). |
| `Skipped: the QNX secrets are not available to this run.` | Normal for a pull request from a fork: GitHub gives it no secrets. The check passes without running. |
| `QNX did not answer on SSH` | Look at the kernel output printed above the message. `qemu-cpu` selects another QEMU CPU model. |

## 6. Read the result

The run page shows an annotation with the counts, for example
`Tests on QNX 8.0.0: 11 passed, 0 failed of 11 (TAP)`, and two notices: the target's `uname -a` line and
whether the SDP was installed or restored from the cache. The job summary adds a table and, when a test
fails, the names of the failing tests and the last lines of output. The action also sets outputs
(`result`, `total`, `passed`, `failed`) for later steps.

## 7. A test that passes on Linux and fails on QNX

[Pull request #1](https://github.com/big14way/setup-qnx/pull/1) adds a stress test to the demo library:

```c
for (i = 0; i < 200; i++) {
    size_t n = (size_t)rand() % sizeof(in) + 1;     /* sizeof(in) is 60000 */
    ...
}
check(largest > 40000, "the random chunks include large ones (over 40000 bytes)");
```

On Linux `rand()` returns values up to 2147483647, so chunks of every size up to 60000 turn up and the
check passes. The C standard only promises that `RAND_MAX` is at least 32767, and on QNX 8.0 it is
exactly that, so no chunk is ever larger than 32768 bytes and the check fails. The pull request's Linux
check is green; its [QNX check](https://github.com/big14way/setup-qnx/actions/runs/48533501805) is red (the
test prints `# RAND_MAX is 32767 here` in that log), and the annotation names the test:

```
Tests failed on QNX 8.0.0: 12 passed, 1 failed of 13 (TAP). Failed: the random chunks include large ones (over 40000 bytes)
```

Nothing about that code looks platform-specific in review. It is the kind of difference that only
shows when the tests run on the target, which is the reason to put QNX in the pull request checks.

## 8. Where to go next

- Add test data with more `files` lines, and give the target more room with
  `image-options: --data-size=2000` if the files are large.
- `test-timeout-minutes` limits the whole test script; `target-cpus` and `target-memory` size the guest.
- [`.github/workflows/libraries.yml`](../.github/workflows/libraries.yml) shows the action on eight
  upstream libraries, including the extra flags some of them need to build for QNX.
