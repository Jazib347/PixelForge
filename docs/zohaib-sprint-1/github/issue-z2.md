## User story

As a PixelForge worker, I want the image divided into disjoint rectangular tasks so that every destination pixel is processed exactly once.

## Implementation

- Implement the shared `Tile` and `make_tiles` contract using half-open bounds.
- Safely calculate right and bottom edges and reject invalid dimensions and tile sizes.

## Acceptance criteria

- Every tile is an in-bounds rectangle. Each image pixel belongs to exactly one tile.
- Exact multiples, partial edge tiles, one-pixel images and tiles larger than the image are covered.
- Zero and negative sizes are rejected without overflow.

## Testing

Count the number of times each pixel is covered for 1×1, 7×5 with size 3, exact multiples and an image smaller than a tile. Assert the partial edge bounds and cover invalid and very large values.

Story points: **3**. Owner: **Zohaib Ahmad**. Reviewer: **Hassan**.
