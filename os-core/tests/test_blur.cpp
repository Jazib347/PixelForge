#include "filters.hpp"
#include "test_helpers.hpp"

#ifdef PIXELFORGE_TEST_TEAM_POOL
#include "thread_pool.hpp"
#else
#include <future>
#endif
#include <filesystem>
#include <iostream>
#include <string_view>

namespace {
using namespace pixelforge;
namespace fs = std::filesystem;

Image buffer_like(const Image& source) {
    return {source.width, source.height, std::vector<std::uint8_t>(source.pixels.size())};
}

Image run_tiled(const Image& source, std::size_t tile_size, std::size_t workers) {
    auto destination = buffer_like(source);
    const auto tiles = make_tiles(source.width, source.height, tile_size);
#ifdef PIXELFORGE_TEST_TEAM_POOL
    ThreadPool pool(workers);
    for (const auto tile : tiles) {
        pool.submit([&, tile] { blur(source, destination, tile); });
    }
    pool.wait_idle();
#else
    // Test-only workers. Each gets disjoint tiles by taking every Nth tile.
    std::vector<std::future<void>> jobs;
    for (std::size_t worker = 0; worker < workers; ++worker) {
        jobs.push_back(std::async(std::launch::async, [&, worker] {
            for (auto i = worker; i < tiles.size(); i += workers) {
                blur(source, destination, tiles[i]);
            }
        }));
    }
    for (auto& job : jobs) {
        job.get();
    }
#endif
    return destination;
}

void check_small_images() {
    const Image tiny{1, 1, {26, 99, 201}};
    require(run_tiled(tiny, 3, 1).pixels == tiny.pixels, "1x1 color changed");

    Image uniform{5, 4, {}};
    for (int i = 0; i < 20; ++i) {
        uniform.pixels.insert(uniform.pixels.end(), {80, 14, 177});
    }
    require(run_tiled(uniform, 2, 3).pixels == uniform.pixels, "uniform color changed");

    const Image manual{2, 2, {0, 27, 1, 9, 18, 2, 18, 9, 3, 27, 0, 5}};
    const auto actual = run_tiled(manual, 1, 1);
    require(actual.width == 2 && actual.height == 2, "blur dimensions");
    require(actual.pixels == std::vector<std::uint8_t>{9, 18, 2, 12, 15, 2,
                                                       15, 12, 2, 18, 9, 3},
            "manual 2x2 clamped blur and rounding");

    const Image line{3, 1, {0, 0, 0, 9, 9, 9, 27, 27, 27}};
    require(run_tiled(line, 2, 1).pixels ==
                std::vector<std::uint8_t>{3, 3, 3, 12, 12, 12, 21, 21, 21},
            "one-row image edge values");
}

void check_tile_and_workers(const fs::path& dir) {
    Image source{6, 4, {}};
    for (std::size_t y = 0; y < source.height; ++y) {
        for (std::size_t x = 0; x < source.width; ++x) {
            if (x < 3) {
                source.pixels.insert(source.pixels.end(), {0, 0, 0});
            } else {
                source.pixels.insert(source.pixels.end(), {255, 150, 30});
            }
        }
    }
    const auto original = source.pixels;
    auto left_only = buffer_like(source);
    blur(source, left_only, {0, 0, 3, 3});
    require(left_only.pixels[6] == 85 && left_only.pixels[7] == 50 && left_only.pixels[8] == 10,
            "left tile must read beyond its edge");
    require(left_only.pixels[9] == 0 && left_only.pixels[60] == 0,
            "single tile wrote outside assigned bounds");

    const auto split = run_tiled(source, 3, 1);
    constexpr std::uint8_t expected_row[]{
        0, 0, 0, 0, 0, 0, 85, 50, 10, 170, 100, 20, 255, 150, 30, 255, 150, 30};
    for (std::size_t i = 0; i < split.pixels.size(); ++i) {
        require(split.pixels[i] == expected_row[i % sizeof expected_row], "seam or wrong edge pixel");
    }

    fs::create_directories(dir);
    const auto decode = [&](const fs::path& name, const Image& image) {
        const auto path = (dir / name).u8string();
        save_image(path, image);
        auto decoded = load_image(path);
        require(decoded.width == source.width && decoded.height == source.height, "decoded blur dimensions");
        return decoded.pixels;
    };
    const auto baseline = decode("one-tile.png", run_tiled(source, 10, 1));
    require(baseline == split.pixels, "one tile produced different decoded colors");
    require(decode("one-worker.png", split) == baseline, "tile size changed decoded pixels");
    require(decode("four-workers.png", run_tiled(source, 3, 4)) == baseline,
            "worker count changed decoded pixels");
    require(decode("different-tiles.png", run_tiled(source, 2, 4)) == baseline,
            "tile size changed decoded pixels with four workers");
    require(source.pixels == original, "blur modified the immutable source");
}

void check_validation() {
    Image image{1, 1, {4, 5, 6}};
    auto destination = buffer_like(image);
    const Tile tile{0, 0, 1, 1};
    require_error<std::invalid_argument>([&] { blur(image, image, tile); }, "separate");
    require_error<std::invalid_argument>([&] { blur(image, destination, {0, 0, 2, 1}); }, "tile");
    require_error<std::invalid_argument>([&] { blur(image, destination, {0, 0, 0, 1}); }, "tile");
    require_error<std::invalid_argument>([&] { blur(Image{1, 1, {}}, destination, tile); }, "pixel buffer");
    require_error<std::invalid_argument>([&] {
        blur(Image{2, 1, {1, 2, 3, 4, 5, 6}}, destination, tile);
    }, "dimensions must match");
}

void write_demo(const fs::path& dir) {
    Image source{96, 64, {}};
    for (std::size_t y = 0; y < source.height; ++y) {
        for (std::size_t x = 0; x < source.width; ++x) {
            if ((x / 8 + y / 8) % 2 == 0) {
                source.pixels.insert(source.pixels.end(), {18, 23, 57});
            } else {
                source.pixels.insert(source.pixels.end(), {246, 194, 85});
            }
        }
    }
    fs::create_directories(dir);
    save_image((dir / "sample-input.png").u8string(), source);
    save_image((dir / "sample-blurred.png").u8string(), run_tiled(source, 11, 4));
}
} // namespace

int main(int argc, char** argv) {
    try {
        if (argc == 3 && std::string_view(argv[1]) == "--demo") {
            write_demo(argv[2]);
            return 0;
        }
        require(argc == 2, "usage: test_blur WORK_DIRECTORY or test_blur --demo OUTPUT_DIRECTORY");
        check_small_images();
        check_tile_and_workers(argv[1]);
        check_validation();
        std::cout << "Blur and decoded parallel determinism checks passed\n";
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
