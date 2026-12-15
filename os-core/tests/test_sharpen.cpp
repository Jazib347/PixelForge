#include "filters.hpp"

#include <algorithm>
#include <iostream>
#include <stdexcept>
#include <vector>

using pixelforge::Image;
using pixelforge::Tile;
using pixelforge::sharpen;

namespace {
void require(bool condition, const char* message)
{
    if (!condition) throw std::runtime_error(message);
}

std::uint8_t pixel(const Image& image, std::size_t x, std::size_t y, std::size_t channel = 0)
{
    return image.pixels[(y * image.width + x) * 3 + channel];
}

void run_tiles(const Image& source, Image& destination, std::size_t tile_size)
{
    for (std::size_t y = 0; y < source.height; y += tile_size) {
        for (std::size_t x = 0; x < source.width; x += tile_size) {
            sharpen(source, destination,
                    Tile{x, y, std::min(x + tile_size, source.width),
                         std::min(y + tile_size, source.height)});
        }
    }
}
}

int main()
{
    try {
        Image constant{3, 3, std::vector<std::uint8_t>(27, 100)};
        Image result{3, 3, std::vector<std::uint8_t>(27)};
        sharpen(constant, result, {0, 0, 3, 3});
        require(result.pixels == constant.pixels, "constant image changed");

        Image hand{3, 3, std::vector<std::uint8_t>(27, 10)};
        for (std::size_t c = 0; c < 3; ++c) hand.pixels[(4 * 3) + c] = 30;
        std::fill(result.pixels.begin(), result.pixels.end(), 0);
        sharpen(hand, result, {1, 1, 2, 2});
        require(pixel(result, 1, 1) == 110, "hand-calculated center pixel mismatch");
        require(pixel(result, 0, 0) == 0, "unassigned destination pixel was written");

        Image low{3, 3, std::vector<std::uint8_t>(27, 20)};
        for (std::size_t c = 0; c < 3; ++c) low.pixels[(4 * 3) + c] = 0;
        sharpen(low, result, {1, 1, 2, 2});
        require(pixel(result, 1, 1) == 0, "lower clamp failed");

        Image high{3, 3, std::vector<std::uint8_t>(27, 0)};
        for (std::size_t c = 0; c < 3; ++c) high.pixels[(4 * 3) + c] = 250;
        sharpen(high, result, {1, 1, 2, 2});
        require(pixel(result, 1, 1) == 255, "upper clamp failed");

        Image source{5, 4, std::vector<std::uint8_t>(60)};
        for (std::size_t i = 0; i < source.pixels.size(); ++i)
            source.pixels[i] = static_cast<std::uint8_t>((i * 37) % 256);
        const auto original = source.pixels;
        Image one_tile{5, 4, std::vector<std::uint8_t>(60)};
        Image many_tiles{5, 4, std::vector<std::uint8_t>(60)};
        run_tiles(source, one_tile, 5);
        run_tiles(source, many_tiles, 2);
        require(one_tile.pixels == many_tiles.pixels, "tile seams changed sharpen output");
        require(source.pixels == original, "sharpen modified the source");
        std::cout << "Sharpen fixtures, clamps, tile seams, and source immutability passed\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
