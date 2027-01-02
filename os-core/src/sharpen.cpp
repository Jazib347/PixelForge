#include "filters.hpp"

#include <algorithm>
#include <cstdint>
#include <utility>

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

void sharpen(const Image& source, Image& destination, const Tile& tile)
{
    for (std::size_t y = tile.y0; y < tile.y1; ++y) {
        for (std::size_t x = tile.x0; x < tile.x1; ++x) {
            for (std::size_t channel = 0; channel < 3; ++channel) {
                const auto center = source.pixels[(y * source.width + x) * 3 + channel];
                std::int32_t value = 5 * static_cast<std::int32_t>(center);
                for (const auto& [dx, dy] : {std::pair{-1, 0}, std::pair{1, 0},
                                             std::pair{0, -1}, std::pair{0, 1}}) {
                    const auto nx = clamp_coordinate(x, source.width, dx);
                    const auto ny = clamp_coordinate(y, source.height, dy);
                    value -= source.pixels[(ny * source.width + nx) * 3 + channel];
                }
                destination.pixels[(y * destination.width + x) * 3 + channel] =
                    static_cast<std::uint8_t>(std::clamp(value, 0, 255));
            }
        }
    }
}

} // namespace pixelforge
