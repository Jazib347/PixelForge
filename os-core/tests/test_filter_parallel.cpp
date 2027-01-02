#include "filters.hpp"
#include "thread_pool.hpp"
#include "tile.hpp"

#include <iostream>
#include <stdexcept>
#include <vector>

using namespace pixelforge;

namespace {
void require(bool condition, const char* message)
{
    if (!condition) throw std::runtime_error(message);
}

Image process(const Image& source, Filter filter, std::size_t workers, std::size_t tile_size)
{
    Image destination{source.width, source.height, std::vector<std::uint8_t>(source.pixels.size())};
    const auto tiles = make_tiles(source.width, source.height, tile_size);
    ThreadPool pool(workers);
    for (const auto& tile : tiles) {
        pool.submit([&source, &destination, filter, tile] { filter(source, destination, tile); });
    }
    pool.wait_idle();
    return destination;
}
}

int main()
{
    try {
        // Odd width and height ensure the edge tiles cover partial rows and columns.
        constexpr std::size_t width = 7;
        constexpr std::size_t height = 5;
        Image source{width, height, std::vector<std::uint8_t>(width * height * 3)};
        for (std::size_t i = 0; i < source.pixels.size(); ++i)
            source.pixels[i] = static_cast<std::uint8_t>((i * 53 + i / 3 * 17) % 256);

        for (const auto filter : {sharpen, sobel}) {
            const auto single = process(source, filter, 1, 7);
            require(single.width == width && single.height == height,
                    "single-worker filter changed odd image dimensions");
            for (const auto tile_size : {1U, 2U, 3U, 7U}) {
                const auto parallel = process(source, filter, 4, tile_size);
                require(parallel.width == width && parallel.height == height,
                        "parallel filter changed odd image dimensions");
                require(single.pixels == parallel.pixels,
                        "filter output changed with thread count or tile size");
            }
        }
        std::cout << "Sharpen and Sobel outputs match across one/four workers and tile sizes\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
