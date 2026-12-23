#include "filters.hpp"

#include <algorithm>
#include <iostream>
#include <stdexcept>
#include <vector>

using pixelforge::Image;
using pixelforge::Tile;
using pixelforge::sobel;

namespace {
void require(bool condition, const char* message)
{
    if (!condition) throw std::runtime_error(message);
}

std::uint8_t value(const Image& image, std::size_t x, std::size_t y)
{
    const auto i = (y * image.width + x) * 3;
    require(image.pixels[i] == image.pixels[i + 1] && image.pixels[i] == image.pixels[i + 2],
            "Sobel output channels differ");
    return image.pixels[i];
}

void run_tiles(const Image& source, Image& destination, std::size_t tile_size)
{
    for (std::size_t y = 0; y < source.height; y += tile_size) {
        for (std::size_t x = 0; x < source.width; x += tile_size) {
            sobel(source, destination,
                  Tile{x, y, std::min(x + tile_size, source.width),
                       std::min(y + tile_size, source.height)});
        }
    }
}
}

int main()
{
    try {
        Image flat{5, 3, std::vector<std::uint8_t>(45, 90)};
        Image output{5, 3, std::vector<std::uint8_t>(45, 0xAA)};
        sobel(flat, output, {0, 0, 5, 3});
        for (std::size_t y = 0; y < 3; ++y)
            for (std::size_t x = 0; x < 5; ++x)
                require(value(output, x, y) == 0, "constant image produced an edge");

        Image edge{5, 3, std::vector<std::uint8_t>(45)};
        for (std::size_t y = 0; y < edge.height; ++y) {
            for (std::size_t x = 0; x < edge.width; ++x) {
                const auto gray = x < 2 ? 0 : 255;
                for (std::size_t c = 0; c < 3; ++c)
                    edge.pixels[(y * edge.width + x) * 3 + c] = static_cast<std::uint8_t>(gray);
            }
        }
        const auto edge_original = edge.pixels;
        Image reference{5, 3, std::vector<std::uint8_t>(45)};
        sobel(edge, reference, {0, 0, 5, 3});
        require(value(reference, 2, 1) == 255, "vertical edge center mismatch");
        require(value(reference, 0, 1) == 0, "flat region should have no edge");

        Image tiled{5, 3, std::vector<std::uint8_t>(45)};
        run_tiles(edge, tiled, 2);
        require(tiled.pixels == reference.pixels, "tile-boundary edge differs from full image");
        require(edge.pixels == edge_original, "Sobel modified its source");

        Image colors{3, 3, std::vector<std::uint8_t>(27)};
        for (std::size_t y = 0; y < 3; ++y)
            for (std::size_t x = 0; x < 3; ++x) {
                const auto i = (y * 3 + x) * 3;
                colors.pixels[i] = static_cast<std::uint8_t>(x == 2 ? 64 : 0);
            }
        Image gray_edge{3, 3, std::vector<std::uint8_t>(27)};
        sobel(colors, gray_edge, {0, 0, 3, 3});
        require(value(gray_edge, 1, 1) == 76, "shared grayscale Sobel result mismatch");
        std::cout << "Sobel flat, edge, grayscale, tile-boundary, and RGB checks passed\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
