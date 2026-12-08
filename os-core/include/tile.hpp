#pragma once

#include <cstddef>
#include <vector>

namespace pixelforge {

struct Tile {
    std::size_t x0;
    std::size_t y0;
    std::size_t x1;
    std::size_t y1;
};

// Return a non-overlapping cover of the image, including partial edge tiles.
std::vector<Tile> make_tiles(std::size_t width, std::size_t height, std::size_t tile_size);

} // namespace pixelforge
