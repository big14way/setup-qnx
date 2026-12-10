# setup-qnx

setup-qnx runs an open-source library's own tests on QNX 8.0 on every pull request: one GitHub Action
installs the QNX SDP from the maintainer's own free licence, boots QNX in QEMU on the runner, runs the
tests on it and reports each result.

It runs today: [SDP 8.0 installed, QNX booted and tests passed on a hosted runner](https://github.com/big14way/setup-qnx/actions/runs/48533472924),
[a pull request that passes on Linux and fails on QNX](https://github.com/big14way/setup-qnx/actions/runs/48533501805),
[eight upstream libraries tested at their current head](#eight-libraries-at-their-current-head), and
[a sweep of QNX's own ports: 10 of 28 no longer build from upstream](docs/sweep-results.md).

Pull requests from forks are skipped, not tested: GitHub gives them no secrets, so their QNX run happens
after merge or from a branch in the repository.

Built for the QNX Global Hackathon (Developer Tooling & Host Tools).
[Demo video (2:15)](https://youtu.be/4LW3kwcXIBs). Step-by-step guide:
[Tutorial: run a C library's tests on QNX 8.0 from GitHub Actions](docs/tutorial.md).

## It runs

Every line below links to the run it comes from. GitHub shows job logs only to signed-in users, so the
log lines these runs are cited for are copied in [docs/evidence.md](docs/evidence.md).

- [A fresh-install run](https://github.com/big14way/setup-qnx/actions/runs/48533472924): SDP 8.0
  installed on a GitHub-hosted runner without a GUI, QNX 8.0.0 booted, the demo library's 11 tests
  passed on it.
- [Later runs](https://github.com/big14way/setup-qnx/actions/runs/48533471097) restore the SDP from an
  encrypted cache instead of installing it.
- [Pull request #1](https://github.com/big14way/setup-qnx/pull/1) passes its Linux check and
  [fails on QNX](https://github.com/big14way/setup-qnx/actions/runs/48533501805), with the failing test
  named: the test takes sizes from `rand()`, and `RAND_MAX` is 32767 on QNX.
- [Eight upstream libraries](#eight-libraries-at-their-current-head), built from their own repositories
  at the current head, ran their own test suites on QNX. Four pass. Four have tests that fail on QNX.
- [A sweep](https://github.com/big14way/setup-qnx/actions/runs/48502786602) ran all 149 of QNX's own
  port builds for QNX 8.0 (107 pass on a plain runner), then ran the 43 that pin an upstream project
  again at that project's current head:
  [10 of the 28 that could be compared no longer build](docs/sweep-results.md).

## Build and run

- **QNX version:** QNX SDP 8.0 (the target reports QNX 8.0.0).
- **Toolchain:** `qcc` and `q++` from the SDP, as `qcc -Vgcc_ntox86_64` or through the CMake toolchain
  file [`toolchain/qnx800.cmake`](toolchain/qnx800.cmake).
- **Target:** the SDP's QEMU x86-64 virtual machine, built with `mkqnximage` and started with
  `qemu-system-x86_64` under KVM on the runner. Tests run on it over SSH.
- **Host:** a GitHub-hosted `ubuntu-24.04` runner. Nothing is installed on your own machine.

To run it yourself, with a free [QNX Everywhere](https://qnx.software/en/developers/get-started/qnx-everywhere)
licence deployed to your myQNX account:

1. Fork this repository and enable Actions on the fork.
2. In the fork's settings, add the secrets `MYQNX_USER`, `MYQNX_PASSWORD` and `QNX_CACHE_PASSPHRASE`
   (any long random string), and the variable `ACCEPT_QNX_LICENSE` with the value `true`.
3. Run the `selftest` workflow from the Actions tab. Its `qnx` job runs
   `make -C examples/ringbuf CC="qcc -Vgcc_ntox86_64" test_ringbuf` on the runner, boots QNX 8.0 in QEMU,
   copies `test_ringbuf` to it and runs it there.
4. The run page shows the notice `Tests on QNX 8.0.0: 11 passed, 0 failed of 11 (TAP)`; the log shows
   the target's `uname -a` line and each test.

Without a licence, [the linked runs](#what-ran-where) show the same thing, and
[the checks below](#try-it-without-a-qnx-licence) run on any machine.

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
- The run page gets one line with how many tests ran, passed and failed on QNX and the names of the
  failing ones, plus the target's `uname -a` line and whether the SDP was installed or restored.
  GoogleTest, CTest, TAP, Unity and Check output are counted.
- Leave both `test` and `ctest` empty to only build. Leave `build` empty to only install the SDP and use
  `qcc` in your own later steps.

Setting it up once:

1. Get a free [QNX Everywhere](https://qnx.software/en/developers/get-started/qnx-everywhere) licence
   and deploy it to your myQNX account.
2. Add three repository secrets: `MYQNX_USER`, `MYQNX_PASSWORD` and `QNX_CACHE_PASSPHRASE` (any long
   random string).
3. Add the workflow above. No licence key is needed when one licence is deployed to the account.

## Eight libraries at their current head

[One workflow run](https://github.com/big14way/setup-qnx/actions/runs/48503325095)
([workflow file](.github/workflows/libraries.yml)) checked out eight libraries from their own
repositories on 10 Dec 2026, built each for QNX 8.0 and ran its own test suite on the target.

| Library | Commit | Tests on QNX 8.0 | Result |
|---|---|---|---|
| [libyaml](https://github.com/yaml/libyaml) | `1ebd83d` | 3 CTest tests | [3 passed](https://github.com/big14way/setup-qnx/actions/runs/48503325095/job/149002845695) |
| [zlib](https://github.com/madler/zlib) | `358aaf6` | 16 CTest tests | [4 passed, 12 skipped](https://github.com/big14way/setup-qnx/actions/runs/48503325095/job/149002845300) (the 12 run `cmake` on the build machine) |
| [tinyxml2](https://github.com/leethomason/tinyxml2) | `8224e42` | 1 CTest test | [1 passed](https://github.com/big14way/setup-qnx/actions/runs/48503325095/job/149002845756) |
| [libexpat](https://github.com/libexpat/libexpat) | `05ebec8` | its own runner, 5688 checks | [5688 passed](https://github.com/big14way/setup-qnx/actions/runs/48503325095/job/149002845677) |
| [cJSON](https://github.com/DaveGamble/cJSON) | `6d9f244` | 22 CTest tests | [21 passed, 1 failed](https://github.com/big14way/setup-qnx/actions/runs/48503325095/job/149002845682): `misc_tests` ends with a segmentation fault |
| [jansson](https://github.com/akheron/jansson) | `02f54e2` | 218 CTest tests | [214 passed, 4 failed](https://github.com/big14way/setup-qnx/actions/runs/48503325095/job/149002845837): `valid__real-exponent`, `valid__real-subnormal-number` and their `__strip` variants print floating-point numbers with different digits |
| [pugixml](https://github.com/zeux/pugixml) | `b6fecd9` | 1 CTest test (989 cases inside) | [failed](https://github.com/big14way/setup-qnx/actions/runs/48503325095/job/149002845872): 7 of the 989 cases fail, all on converting floating-point numbers to and from text |
| [googletest](https://github.com/google/googletest) | `c502cb4` | 63 CTest tests | [42 passed, 18 skipped, 3 failed](https://github.com/big14way/setup-qnx/actions/runs/48503325095/job/149002845659): `googletest-death-test-test`, `googletest-port-test`, `gtest_repeat_test` (the 18 skipped are Python-driven) |

These are results as observed, not diagnosed bugs. Nothing has been reported to the projects yet.

Three of the eight (jansson, googletest, libexpat) needed flags that the upstream build does not set for QNX (`-D_QNX_SOURCE`, `-lm`,
`-lregex`, `-DEXPAT_DEV_URANDOM=ON`); the workflow file lists them per library. QNX's own port files
pass the same kind of flags. Two more libraries were tried and do not build for QNX 8.0 from upstream at
all, [libuv](https://github.com/big14way/setup-qnx/actions/runs/48294213296/job/148269240088) (`dup3`
is undefined at link time) and
[aws-c-common](https://github.com/big14way/setup-qnx/actions/runs/48294213296/job/148269239973)
(a feature-test macro conflict in a system header); QNX builds both from its own forks.

## The sweep

QNX keeps its ports in [qnx-ports/build-files](https://github.com/qnx-ports/build-files). Each port's
pipeline runs when the port's own files change, at a pinned version of the source, so nobody sees when
the upstream project moves on and the port stops building.

`sweep/ports.json` lists the 149 builds for QNX 8.0 in that repository's 141 port workflows, read from
the workflow files on 10 Dec 2026: 40 build only from the upstream project, 80 only from a qnx-ports
fork, 19 from both and 10 fetch their source inside the port's Makefile. The
[sweep workflow](.github/workflows/sweep.yml) installs the SDP with this action and runs every one of
them with QNX's own build files at the refs QNX pins. Where a build pins an upstream project to a
version, it builds a second time with that project at its default branch.

[The run of 10 Dec 2026](https://github.com/big14way/setup-qnx/actions/runs/48502786602):

- 107 of the 149 builds pass at QNX's pinned refs on a plain GitHub runner. The other 42 are listed with
  their first error; they are not counted as findings, because QNX builds them in its own container image.
- 43 builds pin an upstream project to a version. For 28 of them the pinned build passed and the upstream
  project has moved since.
- **10 of those 28 no longer build from upstream head:** METIS, aws-c-cal, bzip2, ceres-solver, glib,
  libexpat, openal-soft, pcre2, sleef and vim. The other 18 still build.

[docs/sweep-results.md](docs/sweep-results.md) has the commit and the first error for each, every build's
status, and how the count is made; [docs/sweep-results.json](docs/sweep-results.json) is the data.
Nothing has been reported to QNX or the projects yet.

## Where QNX is used

| What | File | Output that shows it |
|---|---|---|
| Installing QNX SDP 8.0 with QNX Software Center, without a GUI | [`scripts/sdp.sh`](scripts/sdp.sh) | the notice "QNX SDP 8.0 was installed on this runner" on the page of the [fresh-install run](https://github.com/big14way/setup-qnx/actions/runs/48533472924) |
| Cross-compiling with `qcc -Vgcc_ntox86_64` | [`toolchain/qnx800.cmake`](toolchain/qnx800.cmake), [`selftest.yml`](.github/workflows/selftest.yml) | the build step of every linked run |
| Building a QNX 8.0 image with `mkqnximage` and booting it in QEMU | [`scripts/target.sh`](scripts/target.sh) | the line `Target is up: QNX ... 8.0.0 ... x86pc x86_64` in each run's log |
| Running tests on the QNX target over SSH | [`scripts/target.sh`](scripts/target.sh), [`scripts/ctest_plan.py`](scripts/ctest_plan.py) | the per-test lines and the notice `Tests on QNX 8.0.0: ...` on each run page |
| Building QNX's ports with QNX's build files | [`sweep/run_port.py`](sweep/run_port.py), [`sweep.yml`](.github/workflows/sweep.yml) | the [sweep run](https://github.com/big14way/setup-qnx/actions/runs/48502786602) |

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
| SDP 8.0 installs without a GUI from a QNX Everywhere licence, with no licence key | GitHub-hosted `ubuntu-24.04` | [run 48533472924](https://github.com/big14way/setup-qnx/actions/runs/48533472924) |
| QNX 8.0.0 boots under KVM and the tests run on it over SSH | same | same run: the run page shows the target's `uname` line and the test count; the 11 TAP results are in the log ([excerpt](docs/evidence.md)) |
| The encrypted cache is restored on later runs | same | [run 48533471097](https://github.com/big14way/setup-qnx/actions/runs/48533471097): the run page says "QNX SDP 8.0 was restored from the encrypted cache" |
| A failing test on QNX fails the job and is named | same | [run 48533501805](https://github.com/big14way/setup-qnx/actions/runs/48533501805) on [pull request #1](https://github.com/big14way/setup-qnx/pull/1) |
| Without secrets the action skips cleanly | same | `no-secrets` job in the same runs |
| A project's CTest suite runs on the target | same | the [libraries run](https://github.com/big14way/setup-qnx/actions/runs/48503325095) |
| QNX's 149 port builds run with QNX's build files, each from a clean SDP | GitHub-hosted `ubuntu-22.04` | [sweep run](https://github.com/big14way/setup-qnx/actions/runs/48502786602), [results](docs/sweep-results.md) |
| Boots on AMD EPYC 7763, AMD EPYC 9V74 and Intel Xeon 6975P-C runners | GitHub-hosted `ubuntu-24.04` | [probe run](https://github.com/big14way/setup-qnx/actions/runs/48288651830) |
| Install, cache, boot and copy scripts behave as described, including refusing a tampered cache | any machine, against stand-in tools | `bash tests/test_scripts.sh` (35 checks), in [ci](.github/workflows/ci.yml) |

## Not done

- aarch64 targets. Tests run only on x86-64 QEMU targets, and the target has only been booted on
  `ubuntu-24.04` runners. (The sweep builds QNX's ports for aarch64, but does not run them.)
- Runners without KVM: under QEMU's software emulation QNX boots here but its SSH service does not start.
- None of the library or sweep results above has been diagnosed or reported upstream.
- The sweep builds; it does not run the ports' tests on a target.
- Tests that need a host tool at run time (`cmake -P`, Python) are skipped, not run.
- A pull request from a fork is skipped, because GitHub does not give it secrets.

## Try it without a QNX licence

These parts run anywhere:

```sh
python3 -m unittest discover -s tests -v     # parsers, CTest plan, sweep tools: 61 tests
bash tests/test_scripts.sh                   # install, cache and target scripts against stand-ins: 35 checks
make -C examples/ringbuf check               # the demo library's own tests, natively
python3 sweep/gen_ports.py <clone of qnx-ports/build-files>   # rebuild sweep/ports.json
```

To see it on QNX without setting anything up, open the runs linked above: the run pages of the current
action show the test counts from the QNX target. The logs show every test; GitHub shows them only when
you are signed in, so the lines are also in [docs/evidence.md](docs/evidence.md).

## How this meets the brief

Requirements and judging criteria as worded in the [hackathon rules](https://qnx.devpost.com/rules).

| Requirement | Where it is met |
|---|---|
| Developer Tooling & Host Tools: a host-based tool that builds, tests or otherwise supports software targeting QNX 8.0 | The action builds a project with the SDP and runs its tests on a QNX 8.0 target: [`action.yml`](action.yml), [Use](#use) |
| Public repository with an open-source licence | This repository; [MIT](LICENSE) |
| Genuinely builds for or runs on QNX 8.0 | [What ran where](#what-ran-where): every row links to a run |
| Build and run instructions naming the QNX version, the target and the toolchain | [Build and run](#build-and-run) |
| Evidence of QNX use | [Where QNX is used](#where-qnx-is-used) |
| Demo video under three minutes, public on YouTube | [youtu.be/4LW3kwcXIBs](https://youtu.be/4LW3kwcXIBs), 2:15 |
| Created during the submission period | First commit 7 Dec 2026; see the commit history |
| Third-party software used within its licence | [Your licence stays yours](#your-licence-stays-yours): no QNX file is in the repository, in an artifact or in an unencrypted cache |
| Technological implementation | Headless SDP install, encrypted cache, boot on three runner CPU types, CTest suites run on the target: [step by step](#what-it-does-step-by-step); 61 unit tests and 35 script checks in [ci](.github/workflows/ci.yml) |
| Design | One step in a workflow; results on the run page with the failing tests named; a clean skip without secrets: [Use](#use) |
| Potential impact | Upstream maintainers of the libraries QNX ports can check QNX on every pull request; the [sweep](#the-sweep) found 10 QNX ports that no longer build from upstream |
| Innovation | QNX's published route needs a private SDP image in a registry; this uses the maintainer's own licence and an encrypted Actions cache instead: [Why](#why) |
| Best Codelab/Tutorial | [docs/tutorial.md](docs/tutorial.md), written 10 Dec 2026 |

## Disclosures

Built during the QNX Global Hackathon submission period (first commit 7 Dec 2026). An AI coding assistant
(Claude Code) wrote most of the code under my direction. The install commands follow QNX's published
guide linked above and the QNX Software Center documentation. MIT licence.
