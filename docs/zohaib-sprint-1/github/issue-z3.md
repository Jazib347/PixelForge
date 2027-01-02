## User story

As a PixelForge user, I want a 3×3 blur to produce the same pixels regardless of tile size and worker count so that parallel processing leaves no visible seams.

## Implementation

- Implement the shared `blur(const Image&, Image&, const Tile&)` filter.
- Read from the full immutable source, clamp at the image edges and average nine samples per channel with integer division.
- Write only the assigned half-open tile of a separately allocated destination.

## Acceptance criteria

- Uniform images and a 1×1 image retain their colors. Corner and edge pixels match manual calculations.
- Neighborhoods cross internal tile boundaries and preserve the image dimensions.
- Decoded RGB results match across tile sizes and between one and multiple workers.

## Testing

Use a manual RGB case and a high-contrast split. Save and decode PNG results before comparing variations. Use Hassan's pool when available, with a test-only thread harness for local verification until then.

Story points: **5**. Owner: **Zohaib Ahmad**. Reviewer: **Hassan**.
