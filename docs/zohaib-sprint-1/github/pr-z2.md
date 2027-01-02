## Summary

Implement the shared `make_tiles` function using bounded arithmetic and
half-open rectangles.

## Acceptance criteria completed

- Every pixel in the coverage fixtures belongs to exactly one tile.
- The 7×5 case produces the six expected bounds, including partial edge tiles.
- Single-pixel, undersized and exact-multiple images work. Invalid and
  extreme dimensions and sizes exercise the input and overflow checks.

## Tests and observed results

```sh
cmake -S os-core -B build-z2 -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build-z2 --parallel
ctest --test-dir build-z2 -R '^tile$' --output-on-failure
```

MSVC Release passed **1/1** for Z2. The tile suite also passed in the
combined Windows AddressSanitizer run.

## Known limitations

Coordinates and tile size must fit the positive `ptrdiff_t` range under
the shared unsigned interface. The caller stores all tiles in a vector
and needs enough memory for it.

Closes #9

**Reviewer** — Hassan Liaqat.

**AI disclosure** — Codex assisted with implementation, tests and documentation.
