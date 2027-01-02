## Summary

Implement the shared image I/O functions and vendor the attributed stb
headers. The input decoder produces packed RGB and drops alpha.

## Acceptance criteria completed

- Valid PNG and JPEG fixtures decode to the expected dimensions and RGB bytes.
- A 1×1 PNG round-trip preserves the original pixel.
- Missing, empty, unsupported and corrupted input, oversized or invalid
  dimensions, invalid buffers and output paths produce readable errors.

## Tests and observed results

```sh
cmake -S os-core -B build-msvc -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build-msvc --parallel
ctest --test-dir build-msvc -R '^image$' --output-on-failure
```

MSVC Release passed **1/1** for Z1. The image suite also passed in the
combined Windows AddressSanitizer run. Linux leak detection and Docker
are still pending for these changes.

## Known limitations

The proposed limits are 16 million pixels and 128 MiB of encoded input.
Decodable JPEG corruption without detectable marker or decoder errors
can remain undetected. A failed write can leave a partial output file.

Closes #8

**Reviewer** — Hassan Liaqat.

**AI disclosure** — Codex assisted with implementation, tests and documentation.
