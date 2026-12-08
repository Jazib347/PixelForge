#include "filters.hpp"

namespace pixelforge {

void grayscale(const Image& source, Image& destination, const Tile& tile)
{
    for (std::size_t y = tile.y0; y < tile.y1; ++y) {
        std::size_t index = (y * source.width + tile.x0) * 3;
        for (std::size_t x = tile.x0; x < tile.x1; ++x, index += 3) {
            const auto gray = grayscale_value(
                source.pixels[index], source.pixels[index + 1], source.pixels[index + 2]);
            destination.pixels[index] = gray;
            destination.pixels[index + 1] = gray;
            destination.pixels[index + 2] = gray;
        }
    }
}

} // namespace pixelforge
