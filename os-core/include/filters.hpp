#pragma once

#include "image.hpp"
#include "tile.hpp"

namespace pixelforge {

// Filters receive separate, equally sized buffers and valid, half-open tiles.
// Only pixels inside the tile may be written. Neighborhood reads clamp to
// the source image boundary and can cross tile boundaries.
using Filter = void (*)(const Image&, Image&, const Tile&);

constexpr std::uint8_t grayscale_value(std::uint8_t red, std::uint8_t green, std::uint8_t blue)
{
    return static_cast<std::uint8_t>((77 * red + 150 * green + 29 * blue + 128) / 256);
}

void grayscale(const Image& source, Image& destination, const Tile& tile);
void blur(const Image& source, Image& destination, const Tile& tile);
void sharpen(const Image& source, Image& destination, const Tile& tile);
void sobel(const Image& source, Image& destination, const Tile& tile);

} // namespace pixelforge
