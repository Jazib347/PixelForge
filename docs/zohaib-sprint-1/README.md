# PixelForge Sprint 1 contribution

Zohaib Ahmad · CC323L Operating Systems Lab · V17 · Haroon Waheed

Reviewer **Hassan Liaqat** · **13 of 52** story points · Sprint **1 of 4**

| Story | Branch | Points |
| --- | --- | ---: |
| [#8 Validated image loading and saving](https://github.com/Jazib347/PixelForge/issues/8) | `feat/8-image-loading` | 5 |
| [#9 Complete image tiling](https://github.com/Jazib347/PixelForge/issues/9) | `feat/9-image-tiling` | 3 |
| [#10 Seam-free box blur](https://github.com/Jazib347/PixelForge/issues/10) | `feat/10-box-blur` | 5 |

## Core interfaces

The public headers use the types and function signatures from Jazib's
controller branch. Include `image.hpp`, `tile.hpp` or `filters.hpp` and use
the `pixelforge` namespace.

- `Image` stores the width and height in pixels and owns its bytes in a
  `std::vector<std::uint8_t>`. The vector releases its memory when its
  owning image goes out of scope. Each pixel has three adjacent values, in
  red, green and blue order. Pixel `(x, y)` starts at
  `3 * (y * width + x)`. A complete row comes before the next row.
- `load_image("input.jpg")` or `load_image("input.png")` loads into packed
  8-bit RGB. The bytes identify the format. Alpha is discarded without
  blending with a background. Grayscale inputs are expanded to RGB.
- `save_image("output.png", image)` writes PNG. It validates the buffer
  length and checks for errors opening, writing and closing the file.
  The output may be partial if an I/O error happens after opening the path.
- The proposed limit is **16,000,000 pixels**, or **48,000,000 RGB bytes**
  per image buffer. Input files are also capped at **128 MiB** before
  reading. Size arithmetic is checked before decoding the pixels.
- The loader reports errors with a file path. It checks PNG chunk checksums
  and the PNG end chunk, requires the JPEG end marker and reports decoder
  failures. The PNG and JPEG end markers must be at the end of their file.
  JPEG does not have a file-wide checksum, so some changed JPEG bytes can
  still form a decodable image. Paths are interpreted as UTF-8.
  See the vendored code and attribution in the [third-party README](../../os-core/third_party/README.md).
- `make_tiles(width, height, side)` walks left to right, then top to
  bottom. It advances to each computed edge. Edge calculations use the
  remaining width or height to avoid overflow. Each tile includes its
  starting coordinates and excludes its ending coordinates. Dimensions and
  tile size must fit the positive `std::ptrdiff_t` range under the team's
  unsigned interface, which also catches converted negative arguments.
- `blur(source, destination, tile)` reads nine RGB samples per output
  pixel, adds each channel independently and divides each sum by nine.
  Coordinates clamp at the outer edge of the full source. A tile can read
  source pixels across any internal tile boundary, so the result is
  independent of the partition. Each task writes only the destination
  pixels in its own tile. The blur rejects in-place use and invalid
  buffers, dimensions and tile bounds.

## Build, test and demo

Run from the repository root with the three stories present. For a fresh
local verification branch from the team repository, run these commands in
a clean clone once the three branch refs are available.

```sh
git fetch origin
git switch -c verify/zohaib-sprint-1 origin/main
git merge --no-edit origin/feat/8-image-loading
git merge --no-edit origin/feat/9-image-tiling
git merge --no-edit origin/feat/10-box-blur
```

On Linux with GCC or Clang and CMake installed:

```sh
cmake -S os-core -B os-core/build -DCMAKE_BUILD_TYPE=Release
cmake --build os-core/build --parallel
ctest --test-dir os-core/build --output-on-failure
os-core/build/test_blur --demo os-core/build/demo
cmake -S os-core -B os-core/build/asan -DCMAKE_BUILD_TYPE=RelWithDebInfo -DPIXELFORGE_SANITIZE=ON
cmake --build os-core/build/asan --parallel
ASAN_OPTIONS=detect_leaks=1 UBSAN_OPTIONS=halt_on_error=1 ctest --test-dir os-core/build/asan --output-on-failure
```

The demo creates `sample-input.png` and `sample-blurred.png` inside the
build directory. The test suite compares decoded RGB values and dimensions.

On Windows, open **x64 Native Tools Command Prompt for VS 2026**, change
to the repository root, then run the same commands with Ninja. The build
paths below are the ones used for the recorded Windows runs. Use
`os-core/build` if you want the team's existing Git ignore rule to cover
your own build.

```bat
set "CMAKE_TOOLS=C:\Program Files\Microsoft Visual Studio\18\Community\Common7\IDE\CommonExtensions\Microsoft\CMake"
set "PATH=%CMAKE_TOOLS%\CMake\bin;%CMAKE_TOOLS%\Ninja;%PATH%"
cmake -S os-core -B build-msvc -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build-msvc --parallel
ctest --test-dir build-msvc --output-on-failure
build-msvc\test_blur.exe --demo build-msvc\demo
cmake -S os-core -B build-asan -G Ninja -DCMAKE_BUILD_TYPE=RelWithDebInfo -DPIXELFORGE_SANITIZE=ON
cmake --build build-asan --parallel
ctest --test-dir build-asan --output-on-failure
```

## Observed validation on 8 December 2026

| Check | Observed result |
| --- | --- |
| MSVC 19.52 C++17 Release, Ninja, `/W4` | Built all three modules. CTest passed **3/3** suites. |
| Separate story builds | Z1 image passed **1/1** and Z2 tiling passed **1/1**. Z3 compiled and its suite passed on the combined branch. |
| Windows AddressSanitizer | CTest passed **3/3** instrumented suites with no sanitizer diagnostics. Windows MSVC ASan does not provide LeakSanitizer or UBSan, and those checks remain pending on Linux. |
| Windows debug CRT leak check | All **3/3** suites reported no outstanding allocations. A separate control executable with one deliberate leak confirmed that leak reporting was active. |
| Demo | Wrote a 96×64 input and blurred PNG to `build-msvc/demo`. |
| Team isolated tests | Jazib's grayscale test and the isolated controller test passed under MSVC. His CLI test had an integer-to-byte conversion warning. The controller also compiled to an object with these story headers first on its include path. |
| Pool and production CLI | Blocked on `thread_pool.cpp`, `sharpen.cpp` and `sobel.cpp`. The test-only worker harness confirmed identical decoded results with one or four workers and several tile sizes. |
| Team Actions and Docker | Inspected the Makefile, Dockerfile and Linux workflow at `c6f7d20`. The existing teammate workflow reported success for that revision. This workspace lacks a usable Linux toolchain and Docker runtime, so these story commits still need Linux and Docker runs. [Team workflow run](https://github.com/Jazib347/PixelForge/actions/runs/48036680715) |

The team isolated tests were run from an ignored extract of
`team/feat/3-sprint-delivery`. These commands reproduce those checks in an
x64 Visual Studio developer prompt from the repository root. They use the
source files and flags from the team's Makefile.

```bat
mkdir build-team
git archive --format=zip --output=build-team/delivery.zip team/feat/3-sprint-delivery
cd build-team
tar -xf delivery.zip
cl /nologo /std:c++17 /EHsc /W4 /Ios-core/include os-core/src/grayscale.cpp os-core/tests/test_grayscale.cpp /Fe:test-team-grayscale.exe
test-team-grayscale.exe
cl /nologo /std:c++17 /EHsc /W4 /DPIXELFORGE_TEST_CLI /DPIXELFORGE_ISOLATED_TEST /Ios-core/include os-core/src/main.cpp os-core/src/grayscale.cpp os-core/tests/test_cli.cpp os-core/tests/cli_doubles.cpp /Fe:test-team-cli.exe
test-team-cli.exe
cl /nologo /std:c++17 /EHsc /W4 /c /I../os-core/include /Ios-core/include os-core/src/main.cpp /Fo:controller-contract.obj
cd ..
```

For the Windows leak check, the following `leak_report.cpp` was placed
under the ignored `build-crt` directory and linked into the debug CRT
test executables.

```cpp
#include <crtdbg.h>

namespace {
struct ReportLeaks {
    ReportLeaks() {
        _CrtSetReportMode(_CRT_WARN, _CRTDBG_MODE_FILE);
        _CrtSetReportFile(_CRT_WARN, _CRTDBG_FILE_STDERR);
        _CrtSetDbgFlag(_CRTDBG_ALLOC_MEM_DF | _CRTDBG_LEAK_CHECK_DF);
    }
} report_leaks;
}
```

Run the following in the x64 developer command prompt.

```bat
cd build-crt
cl /nologo /std:c++17 /EHsc /W4 /MDd /I../os-core/include /c leak_report.cpp ../os-core/src/image.cpp ../os-core/src/tile.cpp ../os-core/src/blur.cpp
for %s in (image tile blur) do cl /nologo /std:c++17 /EHsc /W4 /MDd /I../os-core/include ../os-core/tests/test_%s.cpp leak_report.obj image.obj tile.obj blur.obj /Fe:crt-%s.exe
for %s in (image tile blur) do crt-%s.exe %s-test-data
cd ..
```

## Team handoff

Jazib can load the image, preallocate
`Image destination{source.width, source.height, std::vector<std::uint8_t>(source.pixels.size())}`
and call `make_tiles`. Hassan's controller integration can submit one
`blur(source, destination, tile)` call per tile, copying the tile bounds
and borrowing the buffers. Keep the buffers alive and at their original
sizes until the pool drains. After `wait_idle()` succeeds, the controller
can call `save_image(output, destination)`. The existing CLI catches
exceptions and reports the failed processing stage.

Anas can use `os-core/tests/image_fixtures.hpp` for fixed PNG and JPEG bytes
and the demo to generate a high-contrast input. In the blur suite, compare
decoded buffers across tiles and worker counts. When Hassan's
`os-core/src/thread_pool.cpp` is present on Linux, the CMake blur test
links against it and exercises its actual submit and wait interface.

After integrating these stories with the delivery branch and the missing
production modules, run:

```sh
make -C os-core test
make -C os-core test-asan
make -C os-core test-integration
docker build --target isolated -t pixelforge-core-test os-core
docker run --rm pixelforge-core-test
docker build --target production -t pixelforge-core os-core
os-core/pixelforge --input os-core/build/demo/sample-input.png --output os-core/build/demo/cli-blur.png --filter blur --threads 4 --tile-size 11
```

To run the three story suites in an Ubuntu container from a Linux shell,
including LeakSanitizer and UBSan:

```sh
docker run --rm -v "$PWD/os-core:/src:ro" ubuntu:24.04 sh -ec '
  apt-get update
  apt-get install -y --no-install-recommends g++ cmake make
  cmake -S /src -B /tmp/pixel-build -DPIXELFORGE_SANITIZE=ON -DCMAKE_BUILD_TYPE=RelWithDebInfo
  cmake --build /tmp/pixel-build --parallel
  ASAN_OPTIONS=detect_leaks=1 UBSAN_OPTIONS=halt_on_error=1 ctest --test-dir /tmp/pixel-build --output-on-failure
'
```

## Deliverables

- [GitHub drafts and branch instructions](github/README.md)
- [Stand-ups, retrospective and remaining checklist](sprint-notes.md)
- [Viva preparation](viva.md)

**AI assistance disclosure.** Codex helped inspect the repository, write
the C++ modules, prepare tests and documentation, and verify the recorded
results. Zohaib is responsible for reviewing the implementation,
understanding the algorithms and explaining the work during the viva.
