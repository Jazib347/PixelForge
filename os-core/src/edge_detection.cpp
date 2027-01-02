#include "filters.hpp"

#include <algorithm>
#include <cstdint>
#include <cstdlib>

namespace pixelforge {
namespace {

std::size_t clamp_coordinate(std::size_t value, std::size_t extent, int offset)
{
    if (offset < 0) {
        return value == 0 ? 0 : value - 1;
    }
    if (offset > 0) {
        return value + 1 < extent ? value + 1 : extent - 1;
    }
    return value;
}

} // namespace

void sobel(const Image& source, Image& destination, const Tile& tile)
{
    constexpr int gx[3][3]{{-1, 0, 1}, {-2, 0, 2}, {-1, 0, 1}};
    constexpr int gy[3][3]{{-1, -2, -1}, {0, 0, 0}, {1, 2, 1}};

    for (std::size_t y = tile.y0; y < tile.y1; ++y) {
        for (std::size_t x = tile.x0; x < tile.x1; ++x) {
            std::int32_t horizontal = 0;
            std::int32_t vertical = 0;
            for (int dy = -1; dy <= 1; ++dy) {
                for (int dx = -1; dx <= 1; ++dx) {
                    const auto nx = clamp_coordinate(x, source.width, dx);
                    const auto ny = clamp_coordinate(y, source.height, dy);
                    const auto index = (ny * source.width + nx) * 3;
                    const auto gray = grayscale_value(source.pixels[index],
                                                      source.pixels[index + 1],
                                                      source.pixels[index + 2]);
                    horizontal += gx[dy + 1][dx + 1] * static_cast<std::int32_t>(gray);
                    vertical += gy[dy + 1][dx + 1] * static_cast<std::int32_t>(gray);
                }
            }
            const auto magnitude = std::min(255, std::abs(horizontal) + std::abs(vertical));
            const auto intensity = static_cast<std::uint8_t>(magnitude);
            const auto output = (y * destination.width + x) * 3;
            destination.pixels[output] = intensity;
            destination.pixels[output + 1] = intensity;
            destination.pixels[output + 2] = intensity;
        }
    }
}

} // namespace pixelforge
