#include "tile.hpp"
#include "test_helpers.hpp"

#include <iostream>
#include <limits>

namespace {
using namespace pixelforge;

void check_tile(const Tile& actual, const Tile& expected) {
    require(actual.x0 == expected.x0 && actual.y0 == expected.y0 &&
            actual.x1 == expected.x1 && actual.y1 == expected.y1, "tile bounds");
}

std::vector<Tile> check_coverage(std::size_t width, std::size_t height,
                                 std::size_t size, std::size_t expected_count) {
    const auto tiles = make_tiles(width, height, size);
    require(tiles.size() == expected_count, "tile count");
    std::vector<unsigned> coverage(width * height, 0);
    for (const auto& tile : tiles) {
        require(tile.x0 < tile.x1 && tile.x1 <= width &&
                tile.y0 < tile.y1 && tile.y1 <= height, "tile must lie inside image");
        for (auto y = tile.y0; y < tile.y1; ++y) {
            for (auto x = tile.x0; x < tile.x1; ++x) {
                ++coverage[y * width + x];
            }
        }
    }
    for (const auto count : coverage) {
        require(count == 1, "every pixel must belong to exactly one tile");
    }
    return tiles;
}

void run() {
    check_tile(check_coverage(1, 1, 1, 1).front(), {0, 0, 1, 1});
    check_tile(check_coverage(2, 3, 10, 1).front(), {0, 0, 2, 3});
    check_tile(check_coverage(6, 9, 3, 6).back(), {3, 6, 6, 9});
    check_coverage(5, 3, 2, 6);
    const auto partial = check_coverage(7, 5, 3, 6);
    const std::vector<Tile> expected{
        {0, 0, 3, 3}, {3, 0, 6, 3}, {6, 0, 7, 3},
        {0, 3, 3, 5}, {3, 3, 6, 5}, {6, 3, 7, 5}};
    for (std::size_t i = 0; i < expected.size(); ++i) {
        check_tile(partial[i], expected[i]);
    }

    require_error<std::invalid_argument>([] { make_tiles(0, 1, 1); }, "dimensions");
    require_error<std::invalid_argument>([] { make_tiles(1, 0, 1); }, "dimensions");
    require_error<std::invalid_argument>([] { make_tiles(static_cast<std::size_t>(-2), 1, 1); }, "dimensions");
    require_error<std::invalid_argument>([] { make_tiles(1, 1, 0); }, "tile size");
    require_error<std::invalid_argument>([] { make_tiles(1, 1, static_cast<std::size_t>(-3)); }, "tile size");

    const auto large = static_cast<std::size_t>(std::numeric_limits<std::ptrdiff_t>::max());
    const auto safe_edge = make_tiles(large, 1, large - 1);
    require(safe_edge.size() == 2, "large partial tile count");
    check_tile(safe_edge.back(), {large - 1, 0, large, 1});
    require_error<std::length_error>([&] { make_tiles(large, large, 1); }, "too many tiles");
}
} // namespace

int main() {
    try {
        run();
        std::cout << "Tiling checks passed\n";
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
