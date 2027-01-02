# PixelForge viva guide

**What is PixelForge?** It is an image-processing project. In Sprint 1,
the C++ core loads an image, gives tiles to workers and writes the final
image. The workers can run in parallel.

**What did I implement?** I implemented PNG and JPEG loading, PNG saving,
complete tiling and the 3×3 box blur. Jazib owns the controller. Hassan
owns the worker pool.

**What is RGB?** Each pixel stores three color values for red, green and
blue. Here each value is an 8-bit number from 0 to 255. A pixel such as
`(255, 0, 0)` is red. We discard the alpha value, which describes
transparency, when loading PNGs with alpha.

**What is row-major order?** The first row is stored from left to right,
followed by the second row, and so on. Each pixel uses three consecutive
bytes, so the first byte of pixel `(x, y)` is at
`(y * width + x) * 3`. For width 7, pixel `(2, 1)` starts at byte
27. Its red, green and blue bytes are 27, 28 and 29.

**What are tiles and half-open bounds?** Tiles are small rectangles that
workers can process independently. In `[0, 3)` the pixels are at 0, 1 and
2. The next tile can start at 3. On the right or bottom, use the image
edge as the end if fewer than three pixels remain.

```text
       x  0 1 2 | 3 4 5 | 6
    y=0   A A A | B B B | C
    y=1   A A A | B B B | C
    y=2   A A A | B B B | C
          ------+-------+--
    y=3   D D D | E E E | F
    y=4   D D D | E E E | F
```

For a 7×5 image and tile size 3, tile A is `[0,3) × [0,3)`. Tile F is
`[6,7) × [3,5)`, so it is one pixel wide and two pixels tall. The six
tile areas add up to `9 + 9 + 3 + 6 + 6 + 2 = 35`. The unit test also
counts each pixel and expects a count of one.

**How does the box blur work?** For each output pixel, take the 3×3
neighborhood around the same source pixel. Add nine red values, nine green
values and nine blue values separately. Integer division by 9 rounds each
result down. Here are three separate channel grids around a center pixel.

```text
Red             Green           Blue
  0  10  20      30  30  30       0   0   0
 30  40  50      30  30  30       0  10   0
 60  70  90      30  30  30       0   0   0

370 / 9 = 41    270 / 9 = 30     10 / 9 = 1
Output center pixel = (41, 30, 1)
```

At the top-left corner, the requested x coordinates are `-1, 0, 1`
and the requested y coordinates are also `-1, 0, 1`. Clamp each list to
`0, 0, 1`, so the corner pixel contributes four times. An internal tile
edge uses the real neighboring pixels across that edge, which prevents
tile seams.

**Why use two buffers?** Every worker must read the original pixels. If one
worker rewrites a source pixel, another could read the blurred value and
produce a different result. With two buffers, reads from the source can
overlap safely. Each destination byte belongs to one tile, so two workers
cannot write the same byte.

**How does the pool use this?** The controller loads the image, allocates
the destination and creates the tiles. For each tile it submits a task
that reads from the source and writes to that tile in the destination.
The controller waits for all tasks before saving. The local test runs
one worker and four workers and compares the decoded output pixels.
The team pool check needs Hassan's implementation.

**How do we validate images?** Check whether the file opens and is
nonempty, inspect its format markers, check dimensions and pixel limits,
and check if decoding succeeds. We verify PNG checksums and end markers.
When saving, the vector length must equal `width * height * 3`, and
the write and close must succeed.

**How do we check for memory problems?** AddressSanitizer can detect
invalid memory reads and writes. Our Windows instrumented tests passed.
The Windows debug heap also reported no outstanding allocations in the
three tests. On Linux we can repeat the leak check using LeakSanitizer
and run UBSan for undefined behavior.
The decoder buffer is held by a smart pointer that calls
`stbi_image_free` on exit.
