# setup-qnx

setup-qnx runs an open-source library's own tests on QNX 8.0 on every pull request: one GitHub Action
installs the QNX SDP from the maintainer's own free licence, boots QNX in QEMU on the runner, runs the
tests on it and reports the results.

> **Status, 7 Dec 2026: not yet run on QNX.** The code below is written and its host-side parts are
> tested, but no run has installed the SDP or booted a QNX target yet. This section is replaced with
> links to real runs as they happen. Built for the QNX Global Hackathon (Developer Tooling & Host Tools).

## Why

QNX ports many open-source libraries and sends the changes upstream. After that, the upstream project has
no way to know whether its next commit still builds or passes on QNX. QNX's own guide says so: "Currently,
there is no automated way for the upstream maintainers to verify if the build succeeds or if iterative
changes to the library causes any build errors"
([Setting up QNX build pipelines in open-source repositories](https://qnx.software/en/blog/2026/setting-up-qnx-build-pipelines-in-open-source-repositories), 23 Nov 2026).
That guide then lists the manual steps: build a private container image with the SDP, store it in a
registry, write the QEMU command line, copy files with `scp`, check exit codes by hand.

setup-qnx is those steps as one action.

## Use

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
          license-key: ${{ secrets.QNX_LICENSE_KEY }}
          cache-passphrase: ${{ secrets.QNX_CACHE_PASSPHRASE }}
          accept-qnx-license: true
          build: |
            cmake -B build -DCMAKE_TOOLCHAIN_FILE=$SETUP_QNX_TOOLCHAIN -DBUILD_TESTING=ON
            cmake --build build -j
          files: build/tests
          test: ./tests/run_all
```

- `build` runs on the runner with the SDP environment (`qcc`, `q++`, `QNX_HOST`, `QNX_TARGET`).
- `files` are copied to the QNX target. `test` runs there, from the folder they were copied into.
- The job summary shows the target's `uname -a`, how many tests ran, passed and failed (GoogleTest,
  CTest, TAP and Unity output are counted), and the failing test names.
- Leave `test` empty to only build. Leave `build` empty to only install the SDP and use `qcc` in your
  own later steps.

## What it does, step by step

| Step | What happens | Where in the code |
|---|---|---|
| 1 | Checks that the secrets are present. On a pull request from a fork they are not, so the action writes a notice and skips. | `scripts/sdp.sh check` |
| 2 | Restores the SDP from the Actions cache and decrypts it. | `scripts/sdp.sh unpack` |
| 3 | On a cache miss: signs in to myQNX, installs QNX Software Center and SDP 8.0 without a GUI, then encrypts the result into the cache. | `scripts/sdp.sh install`, `pack` |
| 4 | Runs your build with the SDP environment. | `action.yml` |
| 5 | Builds a QNX image with `mkqnximage`, boots it in QEMU (KVM when the runner has it) and waits for SSH. | `scripts/target.sh up` |
| 6 | Copies your files to the target, runs your tests there, stops the target. | `scripts/target.sh run`, `down` |
| 7 | Counts the results and writes the job summary. | `scripts/summary.py` |

## Your licence stays yours

The QNX SDP is licensed software and cannot be redistributed, so this repository contains none of it and
the action never uploads it.

- Each maintainer uses their own free [QNX Everywhere](https://qnx.software/en/developers/get-started/qnx-everywhere)
  licence. The account, password and licence key are GitHub secrets.
- The install accepts the QNX licence terms for that account, so it only runs when you set
  `accept-qnx-license: true`.
- The cached copy of the SDP is encrypted (AES-256, key derived from `cache-passphrase`) and checked with
  an HMAC before use. A workflow without the passphrase, such as one from a fork, cannot read it.
- Nothing from the SDP is written to logs or artifacts. The boot image is built and deleted on the runner.

## Limits

- x86-64 QEMU targets only. Runs on GitHub-hosted `ubuntu-22.04` and `ubuntu-24.04` runners.
- Pull requests from forks are skipped, because GitHub does not give them secrets.
- The first run installs the SDP and is slow. Later runs use the cache.

## Try it without a QNX licence

These parts run anywhere:

```sh
python3 -m unittest discover -s tests -v     # result parser: 13 tests
make -C examples/ringbuf check               # the demo library's own tests, natively
python3 sweep/gen_ports.py <clone of qnx-ports/build-files>   # rebuild sweep/ports.json
```

## The sweep (in progress)

`sweep/ports.json` lists the 141 ports in [qnx-ports/build-files](https://github.com/qnx-ports/build-files)
whose pipelines build for QNX 8.0, read from that repository's own workflow files on 7 Dec 2026:
35 build straight from the upstream project, 77 build only from a qnx-ports fork, 19 use both and
10 fetch their source inside the port's Makefile. Those pipelines run when a port's files change, at a
pinned version. The sweep will build each upstream at its current main with the same build files and
report which no longer build. No results yet.

## Not done

- No run on QNX yet (see Status).
- aarch64 targets.
- The sweep results.

## Disclosures

Built during the QNX Global Hackathon submission period (first commit 7 Dec 2026). An AI coding assistant
(Claude Code) wrote most of the code under my direction. The install commands follow QNX's published
guide linked above. MIT licence.
