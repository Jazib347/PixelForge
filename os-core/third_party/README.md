# Third-party code

The `stb/` directory contains unmodified `stb_image.h` 2.34,
`stb_image_write.h` 1.19 and the upstream `LICENSE` from Sean Barrett and
the stb contributors. Each header also retains its original credits and
license text. PixelForge uses the MIT license option for these headers.
See the [pinned upstream stb revision](https://github.com/nothings/stb/tree/6b5799bae8a1fe3792691ef4b72ae26434c3e799).

`src/image.cpp` defines both implementation macros once. It enables just
the PNG and JPEG decoders. Keep these macros in that translation unit and
link `pixelforge_core` once from consumers.
