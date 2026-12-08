## Summary

Implement the shared 3×3 box blur with clamping at image edges, plus
deterministic tests and a small demo.

## Acceptance criteria completed

- Each output channel uses the floor of the nine-sample average.
- A uniform color, a single pixel, hand-calculated corners and edges, and
  a sharp line between tiles produce the expected RGB values.
- Each worker writes only its tile. Decoded results match across tile
  sizes and between one and four local workers.

## Tests and observed results

With all three story branches combined:

```sh
cmake -S os-core -B build-msvc -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build-msvc --parallel
ctest --test-dir build-msvc --output-on-failure
cmake -S os-core -B build-asan -G Ninja -DCMAKE_BUILD_TYPE=RelWithDebInfo -DPIXELFORGE_SANITIZE=ON
cmake --build build-asan --parallel
ctest --test-dir build-asan --output-on-failure
```

Release and Windows ASan each passed **3/3** suites. The Windows debug
heap reported no outstanding allocations in all three suites. The demo command
`build-msvc/test_blur.exe --demo build-msvc/demo` generated two 96×64 PNGs.

## Known limitations

The combined test requires Z1 and Z2. The team worker pool and production
CLI were unavailable for end-to-end testing. Linux and Docker checks are
pending. The CMake blur test uses the team pool on Linux once the pool
implementation is present.

Closes #10

**Reviewer** — Hassan Liaqat.

**AI disclosure** — Codex assisted with implementation, tests and documentation.
