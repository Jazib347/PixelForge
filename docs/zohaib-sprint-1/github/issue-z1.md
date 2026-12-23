## User story

As a PixelForge user, I want to load ordinary PNG and JPEG images and save a PNG so that I can process my photos from the terminal.

## Implementation

- Implement `load_image` and `save_image` using the shared `Image` interface and vendored, attributed stb headers.
- Decode into packed row-major 8-bit RGB and discard alpha. Keep disk operations outside the worker queue.
- Validate files, dimensions, checked buffer sizes and output writes. Use 16 million pixels as the proposed default limit.

## Acceptance criteria

- PNG and JPEG inputs preserve their dimensions and produce the expected RGB values.
- The output is a PNG whose decoded dimensions and pixels match the supplied RGB buffer.
- Missing, empty, unsupported and corrupted inputs, invalid dimensions or buffers, oversized images and output failures produce readable exceptions.

## Testing

Use deterministic PNG and JPEG fixtures, an exact tiny PNG round-trip, malformed input cases, size checks and unwritable paths. Run the module with available sanitizers.

Story points: **5**. Owner: **Zohaib Ahmad**. Reviewer: **Hassan**.
