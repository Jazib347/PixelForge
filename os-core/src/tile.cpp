#include "tile.hpp"

#include <algorithm>
#include <limits>
#include <stdexcept>

namespace pixelforge {

std::vector<Tile> make_tiles(std::size_t width, std::size_t height, std::size_t tile_size) {
    // The public interface uses size_t. Reject values outside the positive
    // ptrdiff_t range, including negative signed values converted to size_t.
    constexpr auto max_coordinate = static_cast<std::size_t>(
        std::numeric_limits<std::ptrdiff_t>::max());
    if (width == 0 || height == 0 || width > max_coordinate || height > max_coordinate) {
        throw std::invalid_argument("image dimensions must be positive and within the coordinate range");
    }
    if (tile_size == 0 || tile_size > max_coordinate) {
        throw std::invalid_argument("tile size must be positive and within the coordinate range");
    }

    // Compute ceil(dimension / tile_size) without adding to the dimension.
    const auto columns = 1 + (width - 1) / tile_size;
    const auto rows = 1 + (height - 1) / tile_size;
    std::vector<Tile> tiles;
    if (columns > tiles.max_size() / rows) {
        throw std::length_error("image requires too many tiles");
    }
    tiles.reserve(columns * rows);

    for (std::size_t y = 0; y < height;) {
        const auto y1 = y + std::min(tile_size, height - y);
        for (std::size_t x = 0; x < width;) {
            const auto x1 = x + std::min(tile_size, width - x);
            tiles.push_back({x, y, x1, y1});
            x = x1;
        }
        y = y1;
    }
    return tiles;
}

} // namespace pixelforge
