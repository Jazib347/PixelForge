#include "filters.hpp"
#include "image_validation.hpp"

#include <algorithm>
#include <array>
#include <stdexcept>

namespace pixelforge {

void blur(const Image& source, Image& destination, const Tile& tile) {
    if (&source == &destination) {
        throw std::invalid_argument("blur requires separate source and destination images");
    }
    detail::validate_image(source);
    detail::validate_image(destination);
    if (source.width != destination.width || source.height != destination.height) {
        throw std::invalid_argument("blur source and destination dimensions must match");
    }
    if (tile.x0 >= tile.x1 || tile.y0 >= tile.y1 ||
        tile.x1 > source.width || tile.y1 > source.height) {
        throw std::invalid_argument("blur tile must be nonempty and inside the image");
    }

    constexpr auto channels = detail::rgb_channels;
    for (auto y = tile.y0; y < tile.y1; ++y) {
        const std::array rows{y == 0 ? y : y - 1, y, std::min(y + 1, source.height - 1)};
        for (auto x = tile.x0; x < tile.x1; ++x) {
            const std::array columns{x == 0 ? x : x - 1, x, std::min(x + 1, source.width - 1)};
            std::array<unsigned, channels> sum{};
            for (const auto row : rows) {
                for (const auto column : columns) {
                    const auto input = (row * source.width + column) * channels;
                    for (std::size_t channel = 0; channel < sum.size(); ++channel) {
                        sum[channel] += source.pixels[input + channel];
                    }
                }
            }
            const auto output = (y * source.width + x) * channels;
            for (std::size_t channel = 0; channel < sum.size(); ++channel) {
                destination.pixels[output + channel] = static_cast<std::uint8_t>(sum[channel] / 9);
            }
        }
    }
}

} // namespace pixelforge
