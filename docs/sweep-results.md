# Sweep results, 10 Dec 2026

One [workflow run](https://github.com/big14way/setup-qnx/actions/runs/48502786602) built every QNX 8.0 port in
[qnx-ports/build-files](https://github.com/qnx-ports/build-files/tree/788a1aaf72d07ca65610f0aa5ebd4bdb22f0c6fc)
with QNX's own build files, on GitHub-hosted `ubuntu-22.04` runners with SDP 8.0 installed by this action.
The machine-readable results are in [sweep-results.json](sweep-results.json); this page is
`python3 sweep/report.py` run on that file, plus the notes in the next section.

## How to read it

- A **build** is one build job in one of QNX's port workflows: 149 builds from 141 workflow files.
- **Pinned** means the sources at the refs QNX's workflow checks out. **Head** means the same build with
  each upstream (non-fork) source at its default branch as of the run. Sources from `qnx-ports` forks and
  the build tool `mesonbuild/meson` stay at QNX's ref in both builds.
- 43 builds have an upstream source pinned to a ref, so 43 have a head build.
- Every build starts from the SDP as installed: what one port installs into the SDP is discarded before
  the next build.
- The headline counts a build only when its pinned build passed in this run, its head build ran to a pass
  or a fail, and the commits differ. Everything else is listed but not counted.
- Each build was stopped after 45 minutes. A pinned build that did not pass here is not a finding about
  the port: QNX builds these in its own container image, and this run rebuilt that environment on a plain
  runner from the package list in QNX's Dockerfile.
- These are build results as observed on 10 Dec 2026. Nothing here has been reported to QNX or to the
  upstream projects.

## What stops the ten head builds

Read from the last lines of each build's output in the run's log.

| Port | What the log shows |
|---|---|
| METIS | QNX's patch for GKlib no longer applies to GKlib's `master`. |
| aws-c-cal | `main` asks for `AwsGetVersion.cmake` from aws-c-common; the aws-c-common fork QNX pins (`qnx-v0.12.4`) does not install it. |
| bzip2 | The recipe runs `make clean` in the source tree; `master` has no such Makefile target. |
| ceres-solver | `master` requires Abseil (`find_package(absl)`); the recipe does not provide it. |
| glib | `glib-unix.c` stops with `#error "g_unix_fd_query_path() not supported on this platform"`. |
| libexpat | `xmlparse.c` stops with `#error`: no source of entropy is enabled for QNX. |
| openal-soft | `common/pffft.cpp` does not compile with the SDP's C++ library. |
| pcre2 | After the install step, the recipe's copy of `usr/local/include/pcre2*` finds no files. |
| sleef | The recipe compiles `src/libm/mkrename_gnuabi.c`, which is not in `master`. |
| vim | The link step asks for `cairo` and `pixman-1`, which are not in the target. |

## Counts

**10 of 28** builds that pass at the ref QNX pins no longer pass from their upstream default branch.

Builds in this sweep: 149 (one per build job in QNX's port workflows).

| Build | built | failed | source-not-public | timeout | unsupported |
|---|---|---|---|---|---|
| pinned | 107 | 23 | 4 | 10 | 5 |
| head | 20 | 22 | 0 | 0 | 1 |

### Builds at QNX's pinned ref, fails at upstream head

| Port | Upstream commit | First error |
|---|---|---|
| METIS | KarypisLab/GKlib@a4aeab508e | `error: patch failed: CMakeLists.txt:2` |
| aws-c-cal | awslabs/aws-c-cal@fbea1c3eee | `CMake Error at CMakeLists.txt:13 (message):` |
| bzip2 | libarchive/bzip2@1ea1ac188a | `make[2]: *** No rule to make target 'clean'.  Stop.` |
| ceres-solver | ceres-solver/ceres-solver@88c677f817 | `CMake Error at CMakeLists.txt:153 (find_package):` |
| glib | GNOME/glib@94f25ac1b8 | `../../../../../glib/glib/glib-unix.c:1017:4: error: #error "g_unix_fd_query_path() not supported on this platform"` |
| libexpat | libexpat/libexpat@05ebec80fc | `/home/runner/work/_temp/sweep-work/libexpat/expat/lib/xmlparse.c:163:4: error: #error You do not have support for any sources of high quality entropy enabled. F` |
| openal-soft | libsndfile/libsndfile@396a715dae, kcat/openal-soft@f9745d2810 | `/home/runner/work/_temp/sweep-work/openal-soft/common/pffft.cpp:1603:77: error: no match for 'operator=' (operand types are 'std::__2::span<__Float32x4_t>' and ` |
| pcre2 | PCRE2Project/pcre2@9206b1ee0d | `cp: cannot stat '<QNX SDP>/target/qnx/aarch64le//usr/local/include/pcre2*': No such file or directory` |
| sleef | shibatch/sleef@7623d6cfa2 | `cc1: fatal error: /home/runner/work/_temp/sweep-work/sleef/src/libm/mkrename_gnuabi.c: No such file or directory` |
| vim | vim/vim@5c8595493f | `<QNX SDP>/host/linux/x86_64/usr/bin/aarch64-unknown-nto-qnx8.0.0-ld: cannot find -lcairo: No such file or directory` |

### Builds at QNX's pinned ref and at upstream head

| Port | Upstream commit |
|---|---|
| Fast-CDR | eProsima/Fast-CDR@416eedf242 |
| Fast-DDS | eProsima/Fast-CDR@416eedf242, eProsima/foonathan_memory_vendor@347cb67581 |
| SDL_ttf | freetype/freetype@cee8c45a74 |
| foonathan_memory_vendor | eProsima/foonathan_memory_vendor@347cb67581 |
| freetype | freetype/freetype@cee8c45a74 |
| gflags | gflags/gflags@bdda022e7c |
| graphite | silnrsi/graphite@ca8d821e60 |
| harfbuzz | harfbuzz/harfbuzz@4556337254 |
| libffi | libffi/libffi@1a4d0e12b9 |
| libpng | pnggroup/libpng@0fdef309cc |
| libsndfile | libsndfile/libsndfile@396a715dae |
| libturbo-jpeg | libjpeg-turbo/libjpeg-turbo@4b393201fb |
| nettle | gnutls/nettle@075f781415 |
| sqlite | sqlite/sqlite@01d2ef3cb6 |
| sqlite_orm | fnc12/sqlite_orm@69917bd09a |
| trompeloeil | rollbear/trompeloeil@29a14a3f9c |
| zlib | madler/zlib@358aaf67b3 |
| zstd | facebook/zstd@ec54f30acf |

Not counted, because the ref QNX pins is the commit upstream's default branch is at today: cunit, tree.

### Did not build at QNX's pinned ref on this runner

These say nothing about upstream; the recipe or this runner's host tools need a look.

| Port | Status | First error |
|---|---|---|
| ComputeLibrary | timeout | `stopped after 45 minutes` |
| SuiteSparse | failed | `make[1]: *** [<QNX SDP>/target/qnx/usr/include/mk/qmake-cfg.mk:59: install] Error 1` |
| XNNPACK | failed | `CMake Error at kleidiai-download/kleidiai-prefix/src/kleidiai-stamp/download-kleidiai.cmake:163 (message):` |
| abseil-cpp | source-not-public | `qnx-ports/test-tools: fatal: could not read Username for 'https://github.com': terminal prompts disabled` |
| aws-c-io | failed | `CMake Error at CMakeLists.txt:13 (message):` |
| azure-iot-sdk-c | timeout | `stopped after 45 minutes` |
| boost | failed | `error: No best alternative for libs/context/build/asm_sources` |
| c-ares | failed | `CMake Error at googlemock/cmake_install.cmake:54 (file):` |
| chrony | failed | `make[1]: *** [<QNX SDP>/target/qnx/usr/include/mk/qmake-cfg.mk:59: install] Error 1` |
| gdk-pixbuf | failed | `fatal: destination path 'zlib' already exists and is not an empty directory.` |
| gmp | failed | `make[1]: *** [<QNX SDP>/target/qnx/usr/include/mk/qmake-cfg.mk:59: install] Error 1` |
| gnutls | failed | `make[1]: *** [<QNX SDP>/target/qnx/usr/include/mk/qmake-cfg.mk:59: install] Error 1` |
| googletest | source-not-public | `qnx-ports/test-tools: fatal: could not read Username for 'https://github.com': terminal prompts disabled` |
| grpc.build-aarch64le | timeout | `stopped after 45 minutes` |
| grpc.build-x86_64o | timeout | `stopped after 45 minutes` |
| gtsam.build-4_1_1 | failed | `error: No best alternative for libs/context/build/asm_sources` |
| gtsam.build-4_3a0develop | failed | `error: No best alternative for libs/context/build/asm_sources` |
| gtsam.build-upstream | failed | `error: No best alternative for libs/context/build/asm_sources` |
| libevent | unsupported | `workflow expression not handled: matrix.version.dir` |
| lldpd | unsupported | `workflow expression not handled: matrix.version.ref` |
| lmbench | source-not-public | `qnx-ports/lmbench: fatal: could not read Username for 'https://github.com': terminal prompts disabled` |
| lz4 | failed | `CMake Error: The source directory "/home/runner/work/_temp/sweep-work/lz4/build/cmake" does not exist.` |
| mame | timeout | `stopped after 45 minutes` |
| minicom | failed | `make[1]: *** [<QNX SDP>/target/qnx/usr/include/mk/qmake-cfg.mk:59: install] Error 1` |
| mpfr | failed | `make[1]: *** [<QNX SDP>/target/qnx/usr/include/mk/qmake-cfg.mk:59: install] Error 1` |
| nghttp2 | unsupported | `workflow expression not handled: matrix.qnx_env.sdp` |
| ntpsec | unsupported | `workflow expression not handled: github.workspace` |
| numpy2 | failed | `make[1]: python3.13: No such file or directory` |
| oneTBB | timeout | `stopped after 45 minutes` |
| onnx | source-not-public | `qnx-ports/test-tools: fatal: could not read Username for 'https://github.com': terminal prompts disabled` |
| onnxruntime | timeout | `stopped after 45 minutes` |
| opencv | timeout | `stopped after 45 minutes` |
| pandas | failed | `/home/runner/work/_temp/sweep-work/numpy/numpy/distutils/checks/cpu_sse2.c:14:10: fatal error: emmintrin.h: No such file or directory` |
| pistache | unsupported | `workflow expression not handled: matrix.version.libevent_ref` |
| protobuf | timeout | `stopped after 45 minutes` |
| pytorch | timeout | `stopped after 45 minutes` |
| qt | failed | `CMake Error at /usr/lib/llvm-13/lib/cmake/clang/ClangTargets.cmake:737 (message):` |
| ros2-humble | failed | `/home/runner/work/_temp/sweep-work/.sweep-build.sh: line 14: cd: WORKSPACE: No such file or directory` |
| ros2-jazzy | failed | `/home/runner/work/_temp/sweep-work/.sweep-build.sh: line 14: cd: WORKSPACE: No such file or directory` |
| strongswan | failed | `make[1]: *** [<QNX SDP>/target/qnx/usr/include/mk/qmake-cfg.mk:59: install] Error 1` |
| tensorflow | failed | `/home/runner/work/_temp/sweep-work/numpy/numpy/distutils/checks/cpu_sse2.c:14:10: fatal error: emmintrin.h: No such file or directory` |
| vsomeip | failed | `error: No best alternative for libs/context/build/asm_sources` |

### Every port

| Port | Source | Pinned ref | Upstream head |
|---|---|---|---|
| abseil-cpp | fork | source-not-public | - |
| amqp-cpp | fork | built | - |
| asio | fork | built | - |
| aws-c-cal | mixed | built | failed |
| aws-c-common | fork | built | - |
| aws-c-io | mixed | failed | - |
| aws-crt-cpp | fork | built | - |
| azure-iot-sdk-c | fork | timeout | - |
| bash | fork | built | - |
| benchmark | fork | built | - |
| boost | upstream | failed | failed |
| brotli | fork | built | - |
| bzip2 | upstream | built | failed |
| c-ares | fork | failed | - |
| cairo | upstream | built | - |
| CANdb | fork | built | - |
| capnproto | fork | built | - |
| Catch2 | fork | built | - |
| ceres-solver | mixed | built | failed |
| check | fork | built | - |
| chrony | mixed | failed | failed |
| cJSON | fork | built | - |
| clapack | fork | built | - |
| ComputeLibrary | fork | timeout | - |
| cpuinfo | fork | built | - |
| csmith | fork | built | - |
| cunit | upstream | built | built |
| dlt-daemon | fork | built | - |
| dnsmasq | fork | built | - |
| dump1090 | fork | built | - |
| eigen | fork | built | - |
| epoll | fork | built | - |
| farmhash | fork | built | - |
| Fast-CDR | upstream | built | built |
| Fast-DDS | mixed | built | built |
| flatbuffers | fork | built | - |
| fontconfig | upstream | built | - |
| foonathan_memory_vendor | upstream | built | built |
| FreeImage | fork | built | - |
| freetype | upstream | built | built |
| fribidi | mixed | built | - |
| gdk-pixbuf | upstream | failed | failed |
| gettext-runtime | no-source | built | - |
| gflags | upstream | built | built |
| glib | upstream | built | failed |
| glog | fork | built | - |
| gmp | no-source | failed | - |
| gnutls | mixed | failed | - |
| googletest | fork | source-not-public | - |
| graphene | mixed | built | - |
| graphite | upstream | built | built |
| grpc.build-aarch64le | fork | timeout | - |
| grpc.build-x86_64o | fork | timeout | - |
| gtk | mixed | built | - |
| gtsam.build-4_1_1 | mixed | failed | failed |
| gtsam.build-4_3a0develop | mixed | failed | failed |
| gtsam.build-upstream | upstream | failed | failed |
| harfbuzz | upstream | built | built |
| icu | fork | built | - |
| jansson | fork | built | - |
| kineto | fork | built | - |
| lely-core | fork | built | - |
| libcamera | fork | built | - |
| libdatrie | no-source | built | - |
| libev | fork | built | - |
| libevent | fork | unsupported | - |
| libexpat | upstream | built | failed |
| libffi | upstream | built | built |
| libiconv | no-source | built | - |
| libjson | upstream | built | - |
| libmetal | fork | built | - |
| libpng | upstream | built | built |
| libretro-cores.libretro_2048 | upstream | built | - |
| libretro-cores.libretro_mrboom | upstream | built | - |
| libretro-cores.libretro_retro8 | upstream | built | - |
| libretro-cores.libretro_test | upstream | built | - |
| libsndfile | upstream | built | built |
| libssh2 | fork | built | - |
| libthai | no-source | built | - |
| libturbo-jpeg | upstream | built | built |
| libusb | fork | built | - |
| libuv | fork | built | - |
| libwebsockets | fork | built | - |
| libxkbcommon | fork | built | - |
| libxml2 | fork | built | - |
| libyaml | fork | built | - |
| lighttpd1.4 | fork | built | - |
| lldpd | fork | unsupported | - |
| lmbench | fork | source-not-public | - |
| lua.build | fork | built | - |
| lua.build_no_muslflt | fork | built | - |
| lz4 | no-source | failed | - |
| mame | mixed | timeout | failed |
| memory | upstream | built | - |
| METIS | mixed | built | failed |
| minicom | no-source | failed | - |
| mosquitto | fork | built | - |
| mpfr | no-source | failed | - |
| muslflt | fork | built | - |
| nanosvg | upstream | built | - |
| nettle | upstream | built | built |
| nghttp2 | mixed | unsupported | unsupported |
| ntpsec | no-source | unsupported | - |
| numpy | fork | built | - |
| numpy2 | fork | failed | - |
| oneTBB | fork | timeout | - |
| onnx | fork | source-not-public | - |
| onnxruntime | fork | timeout | - |
| openal-soft | upstream | built | failed |
| OpenBLAS | fork | built | - |
| opencv | fork | timeout | - |
| pandas | fork | failed | - |
| pcre2 | upstream | built | failed |
| perl5 | fork | built | - |
| pistache | fork | unsupported | - |
| pixman | upstream | built | - |
| protobuf | fork | timeout | - |
| pugixml | upstream | built | - |
| pytorch | fork | timeout | - |
| qt | upstream | failed | failed |
| rapidjson.build_master | fork | built | - |
| rapidjson.build_v110 | fork | built | - |
| re2 | fork | built | - |
| restbed | fork | built | - |
| RetroArch | fork | built | - |
| ros2-humble | mixed | failed | failed |
| ros2-jazzy | mixed | failed | failed |
| rtl-sdr | fork | built | - |
| ruy | fork | built | - |
| s2n-tls | fork | built | - |
| SDL | fork | built | - |
| SDL_ttf | mixed | built | built |
| sleef | upstream | built | failed |
| sqlite | upstream | built | built |
| sqlite_orm | upstream | built | built |
| sscep | fork | built | - |
| strongswan | no-source | failed | - |
| SuiteSparse | mixed | failed | failed |
| sysbench | fork | built | - |
| tensorflow | fork | failed | - |
| tinyxml2 | fork | built | - |
| tree | upstream | built | built |
| trompeloeil | upstream | built | built |
| unbound | fork | built | - |
| vim | upstream | built | failed |
| vsomeip | mixed | failed | failed |
| XNNPACK | fork | failed | - |
| zlib | upstream | built | built |
| zstd | upstream | built | built |

