# setup-qnx

setup-qnx runs an open-source library's own tests on QNX 8.0 on every pull request: one GitHub Action
installs the QNX SDP from the maintainer's own free licence, boots QNX in QEMU on the runner, runs the
tests on it and reports each result.

**It runs.** Every line below links to the run it comes from.

- [A fresh-install run](https://github.com/big14way/setup-qnx/actions/runs/48303755706): SDP 8.0
  installed on a GitHub-hosted runner without a GUI, QNX 8.0.0 booted, the demo library's 11 tests
  passed on it.
- [Later runs](https://github.com/big14way/setup-qnx/actions/runs/48301405364) restore the SDP from an
  encrypted cache instead of installing it.
- [Pull request #1](https://github.com/big14way/setup-qnx/pull/1) passes its Linux check and
  [fails on QNX](https://github.com/big14way/setup-qnx/actions/runs/48298281298), with the failing test
  named: the test takes sizes from `rand()`, and `RAND_MAX` is 32767 on QNX.
- [Eight upstream libraries](#eight-libraries-at-their-current-head), built from their own repositories
  at the current head, ran their own test suites on QNX. Four pass. Four have tests that fail on QNX.

Built for the QNX Global Hackathon (Developer Tooling & Host Tools).

## Why

QNX ports many open-source libraries and sends the changes upstream. After that, the upstream project has
no way to know whether its next commit still builds or passes on QNX. QNX's own guide says so: "Currently,
there is no automated way for the upstream maintainers to verify if the build succeeds or if iterative
changes to the library causes any build errors"
([Setting up QNX build pipelines in open-source repositories](https://qnx.software/en/blog/2026/setting-up-qnx-build-pipelines-in-open-source-repositories), 23 Nov 2026).
That guide then lists the manual steps: build a private container image with the SDP, store it in a
registry, write the QEMU command line, copy files with `scp`, check exit codes by hand.

setup-qnx is those steps as one action. Unlike a container image, there is nothing to build, store or
pay for: the SDP is installed from the maintainer's own account and kept in the repository's Actions
cache, encrypted.

## Use

A CMake project needs three lines of its own: how to build, and where the build directory is.

```yaml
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
          build: |
            cmake -B build -DCMAKE_TOOLCHAIN_FILE=$SETUP_QNX_TOOLCHAIN -DBUILD_TESTING=ON
            cmake --build build -j 4
          ctest: build
```

- `build` runs on the runner with the SDP environment (`qcc`, `q++`, `QNX_HOST`, `QNX_TARGET`).
- `ctest` names a CMake build directory. The action reads the list of tests CTest would run, copies the
  build directory to the QNX target and runs each test there, in the directory and with the arguments
  and environment CMake recorded. Tests that run a host tool (`cmake -P`, a Python script) are reported
  as skipped. Add test data that lives outside the build directory with `files`.
- For anything that is not CTest, use `files` and `test` instead: `files` are copied to the target and
  `test` is a script that runs there.
- The job summary shows the target's `uname -a`, how many tests ran, passed and failed, and the names of
  the failing ones. GoogleTest, CTest, TAP, Unity and Check output are counted.
- Leave both `test` and `ctest` empty to only build. Leave `build` empty to only install the SDP and use
  `qcc` in your own later steps.

Setting it up once:

1. Get a free [QNX Everywhere](https://qnx.software/en/developers/get-started/qnx-everywhere) licence
   and deploy it to your myQNX account.
2. Add three repository secrets: `MYQNX_USER`, `MYQNX_PASSWORD` and `QNX_CACHE_PASSPHRASE` (any long
   random string).
3. Add the workflow above. No licence key is needed when one licence is deployed to the account.

## Eight libraries at their current head

[One workflow run](https://github.com/big14way/setup-qnx/actions/runs/48300224731)
([workflow file](.github/workflows/libraries.yml)) checked out eight libraries from their own
repositories on 9 Dec 2026, built each for QNX 8.0 and ran its own test suite on the target.

| Library | Commit | Tests on QNX 8.0 | Result |
|---|---|---|---|
| [libyaml](https://github.com/yaml/libyaml) | `1ebd83d` | 3 CTest tests | [3 passed](https://github.com/big14way/setup-qnx/actions/runs/48300224731/job/148290237986) |
| [zlib](https://github.com/madler/zlib) | `358aaf6` | 16 CTest tests | [4 passed, 12 skipped](https://github.com/big14way/setup-qnx/actions/runs/48300224731/job/148290238282) (the 12 run `cmake` on the build machine) |
| [tinyxml2](https://github.com/leethomason/tinyxml2) | `8224e42` | 1 CTest test | [1 passed](https://github.com/big14way/setup-qnx/actions/runs/48300224731/job/148290238417) |
| [libexpat](https://github.com/libexpat/libexpat) | `05ebec8` | its own runner, 5688 checks | [5688 passed](https://github.com/big14way/setup-qnx/actions/runs/48300224731/job/148290238276) |
| [cJSON](https://github.com/DaveGamble/cJSON) | `6d9f244` | 22 CTest tests | [21 passed, 1 failed](https://github.com/big14way/setup-qnx/actions/runs/48300224731/job/148290238422): `misc_tests` ends with a segmentation fault |
| [jansson](https://github.com/akheron/jansson) | `02f54e2` | 218 CTest tests | [214 passed, 4 failed](https://github.com/big14way/setup-qnx/actions/runs/48300224731/job/148290238465): `valid__real-exponent`, `valid__real-subnormal-number` and their `__strip` variants print floating-point numbers with different digits |
| [pugixml](https://github.com/zeux/pugixml) | `b6fecd9` | 1 CTest test (989 cases inside) | [failed](https://github.com/big14way/setup-qnx/actions/runs/48300224731/job/148290238520): 7 of the 989 cases fail, all on converting floating-point numbers to and from text |
| [googletest](https://github.com/google/googletest) | `fe2dedd` | 63 CTest tests | [42 passed, 18 skipped, 3 failed](https://github.com/big14way/setup-qnx/actions/runs/48300224731/job/148290238761): `googletest-death-test-test`, `googletest-port-test`, `gtest_repeat_test` (the 18 skipped are Python-driven) |

These are results as observed, not diagnosed bugs. Nothing has been reported to the projects yet.

Four of the eight needed flags that the upstream build does not set for QNX (`-D_QNX_SOURCE`, `-lm`,
`-lregex`, `-DEXPAT_DEV_URANDOM=ON`); the workflow file lists them per library. QNX's own port files
pass the same kind of flags. Two more libraries were tried and do not build for QNX 8.0 from upstream at
all, [libuv](https://github.com/big14way/setup-qnx/actions/runs/48294213296/job/148269240088) (`dup3`
is undefined at link time) and
[aws-c-common](https://github.com/big14way/setup-qnx/actions/runs/48294213296/job/148269239973)
(a feature-test macro conflict in a system header); QNX builds both from its own forks.

## The sweep

`sweep/ports.json` lists the 141 ports in [qnx-ports/build-files](https://github.com/qnx-ports/build-files)
whose pipelines build for QNX 8.0, read from that repository's own workflow files on 7 Dec 2026:
35 build straight from the upstream project, 77 build only from a qnx-ports fork, 19 use both and
10 fetch their source inside the port's Makefile. Those pipelines run when a port's files change, at a
pinned version, so nobody sees when upstream moves on and the port stops building.

The [sweep workflow](.github/workflows/sweep.yml) builds every port with QNX's own build files twice:
at the version QNX pins, and at the upstream default branch where the source is not a fork. A port
counts as drifted when the pinned build passes and the head build does not.

A [five-port trial](https://github.com/big14way/setup-qnx/actions/runs/48300253252) on 9 Dec 2026
built all five ports (bzip2, cunit, libexpat, pugixml, zlib) at the pinned version; bzip2 and libexpat
no longer build from their upstream default branch. The first sweep of all 141 ports is
[running](https://github.com/big14way/setup-qnx/actions/runs/48301256640); its counts go here when it
finishes.

## What it does, step by step

| Step | What happens | Where in the code |
|---|---|---|
| 1 | Checks that the secrets are present. On a pull request from a fork they are not, so the action writes a notice and skips. | `scripts/sdp.sh check` |
| 2 | Restores the SDP from the Actions cache and decrypts it. | `scripts/sdp.sh unpack` |
| 3 | On a cache miss: signs in to myQNX, installs QNX Software Center, activates the licence deployed to the account and installs SDP 8.0, all without a GUI, then encrypts the result into the cache. | `scripts/sdp.sh install`, `pack` |
| 4 | Runs your build with the SDP environment. Compiler messages about lines inside SDP headers are printed without the header text. | `action.yml`, `scripts/filter_build.py` |
| 5 | Builds a QNX image with `mkqnximage`, sized for your test files, boots it in QEMU with KVM and waits for SSH. | `scripts/target.sh up` |
| 6 | Copies your files to the target and runs your tests there. With `ctest`, the test list comes from CMake. | `scripts/target.sh run`, `scripts/ctest_plan.py` |
| 7 | Counts the results and writes the job summary. The job fails if a test failed. | `scripts/summary.py` |

The target runs on a fixed QEMU CPU model (`Haswell-noTSX`), so tests see the same CPU on every runner.
This came from a real failure: GitHub's Intel Xeon 6975P-C runners stop the QNX kernel at boot when the
host CPU is passed through. [A probe](https://github.com/big14way/setup-qnx/actions/runs/48288651830)
tried twenty CPU settings on six runners to find models that boot on all of them. `qemu-cpu` overrides
the model.

## Your licence stays yours

The QNX SDP is licensed software and cannot be redistributed, so this repository contains none of it and
the action never uploads it.

- Each maintainer uses their own free QNX Everywhere licence. The account email and password are GitHub
  secrets.
- The install accepts the QNX licence terms for that account, so it only runs when you set
  `accept-qnx-license: true`.
- The cached copy of the SDP is encrypted (AES-256, key derived from `cache-passphrase`) and checked with
  an HMAC before use. A workflow without the passphrase, such as one from a fork, cannot read it.
- The boot image is built and deleted on the runner. Build output is filtered so that text quoted from
  SDP headers does not reach the log.
- A pull request from a fork gets no secrets. The action then skips with a notice instead of failing;
  the `no-secrets` job in [selftest](.github/workflows/selftest.yml) checks this on every run.

Whether your licence allows use on hosted CI runners is between you and QNX; read the terms you accepted.

## What ran where

| Claim | Where it ran | Proof |
|---|---|---|
| SDP 8.0 installs without a GUI from a QNX Everywhere licence, with no licence key | GitHub-hosted `ubuntu-24.04` | [run 48303755706](https://github.com/big14way/setup-qnx/actions/runs/48303755706) |
| QNX 8.0.0 boots under KVM and the tests run on it over SSH | same | same run: `uname` line and 11 TAP results in the log |
| The encrypted cache is restored on later runs | same | [run 48301405364](https://github.com/big14way/setup-qnx/actions/runs/48301405364), step "Restore the encrypted SDP cache" |
| A failing test on QNX fails the job and is named | same | [run 48298281298](https://github.com/big14way/setup-qnx/actions/runs/48298281298) on [pull request #1](https://github.com/big14way/setup-qnx/pull/1) |
| Without secrets the action skips cleanly | same | `no-secrets` job in the same runs |
| A project's CTest suite runs on the target | same | the [libraries run](https://github.com/big14way/setup-qnx/actions/runs/48300224731) |
| Boots on AMD EPYC 7763, AMD EPYC 9V74 and Intel Xeon 6975P-C runners | same | [probe run](https://github.com/big14way/setup-qnx/actions/runs/48288651830) |
| Install, cache, boot and copy scripts behave as described, including refusing a tampered cache | any machine, against stand-in tools | `bash tests/test_scripts.sh` (35 checks), in [ci](.github/workflows/ci.yml) |

## Not done

- aarch64 targets. Only x86-64 QEMU targets on `ubuntu-22.04` and `ubuntu-24.04` runners; only
  `ubuntu-24.04` has been run.
- Runners without KVM: under QEMU's software emulation QNX boots here but its SSH service does not start.
- None of the library results above has been diagnosed or reported upstream.
- Tests that need a host tool at run time (`cmake -P`, Python) are skipped, not run.
- A pull request from a fork is skipped, because GitHub does not give it secrets.

## Try it without a QNX licence

These parts run anywhere:

```sh
python3 -m unittest discover -s tests -v     # parsers, CTest plan, sweep tools: 42 tests
bash tests/test_scripts.sh                   # install, cache and target scripts against stand-ins: 35 checks
make -C examples/ringbuf check               # the demo library's own tests, natively
python3 sweep/gen_ports.py <clone of qnx-ports/build-files>   # rebuild sweep/ports.json
```

To see it on QNX without setting anything up, open the runs linked above: each job summary shows the
target and the per-test results.

## Disclosures

Built during the QNX Global Hackathon submission period (first commit 7 Dec 2026). An AI coding assistant
(Claude Code) wrote most of the code under my direction. The install commands follow QNX's published
guide linked above and the QNX Software Center documentation. MIT licence.
