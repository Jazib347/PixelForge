#include "image.hpp"
#include "../src/image_validation.hpp"
#include "image_fixtures.hpp"
#include "test_helpers.hpp"

#include <algorithm>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <limits>

#ifdef __linux__
#include <sys/stat.h>
#endif

namespace {
using namespace pixelforge;
using pixelforge::detail::image_byte_count;
namespace fs = std::filesystem;

void write_fixture(const fs::path& path, const std::uint8_t* data, std::size_t size) {
    std::ofstream output(path, std::ios::binary);
    output.write(reinterpret_cast<const char*>(data), static_cast<std::streamsize>(size));
    output.close();
    require(static_cast<bool>(output), "could not write test fixture");
}

void run(const fs::path& dir) {
    fs::create_directories(dir);
    const auto png = dir / "rgba.png";
    write_fixture(png, fixtures::rgba_png.data(), fixtures::rgba_png.size());
    const auto rgba = load_image(png.u8string());
    require(rgba.width == 2 && rgba.height == 2, "PNG dimensions");
    require(rgba.pixels == std::vector<std::uint8_t>{9, 170, 240, 30, 20, 10,
                                                    240, 80, 9, 3, 5, 7},
            "PNG RGB values, row order and alpha removal");

    const auto jpeg = dir / "gray.dat";
    write_fixture(jpeg, fixtures::gray_jpeg.data(), fixtures::gray_jpeg.size());
    const auto gray = load_image(jpeg.u8string());
    require(gray.width == 3 && gray.height == 2, "JPEG dimensions");
    require(gray.pixels == std::vector<std::uint8_t>(18, 96), "JPEG decoded RGB values");

    const Image tiny{1, 1, {10, 90, 250}};
    const auto saved = dir / "roundtrip.png";
    save_image(saved.u8string(), tiny);
    const auto loaded = load_image(saved.u8string());
    require(loaded.width == 1 && loaded.height == 1, "round-trip dimensions");
    require(loaded.pixels == tiny.pixels, "round-trip RGB values");

    require_error<std::runtime_error>([&] { load_image((dir / "no-such-file.png").u8string()); }, "cannot open input");
    require_error<std::runtime_error>([&] { load_image(dir.u8string()); }, "regular file");
#ifdef __linux__
    const auto fifo = dir / "image-pipe.png";
    fs::remove(fifo);
    require(mkfifo(fifo.c_str(), 0600) == 0, "could not create test FIFO");
    require_error<std::runtime_error>([&] { load_image(fifo.u8string()); }, "regular file");
    fs::remove(fifo);

    const auto too_large = dir / "too-large.png";
    std::ofstream{too_large, std::ios::binary}.close();
    fs::resize_file(too_large, 128ULL * 1024 * 1024 + 1);
    require_error<std::runtime_error>([&] { load_image(too_large.u8string()); }, "exceeds 128 MiB");
    fs::remove(too_large);
#endif
    const auto empty = dir / "empty.png";
    std::ofstream{empty, std::ios::binary}.close();
    require_error<std::runtime_error>([&] { load_image(empty.u8string()); }, "empty");

    const auto bad = dir / "bad.png";
    write_fixture(bad, fixtures::rgba_png.data(), fixtures::rgba_png.size() - 1);
    require_error<std::runtime_error>([&] { load_image(bad.u8string()); }, "corrupted PNG");
    auto bad_crc = fixtures::rgba_png;
    bad_crc[29] ^= 1;
    write_fixture(bad, bad_crc.data(), bad_crc.size());
    require_error<std::runtime_error>([&] { load_image(bad.u8string()); }, "checksum");
    auto oversized = fixtures::rgba_png;
    // Replace the IHDR width, height and checksum with those for 5000 × 4000.
    constexpr std::uint8_t dimensions[]{0, 0, 0x13, 0x88, 0, 0, 0x0f, 0xa0};
    constexpr std::uint8_t checksum[]{0x16, 0x19, 0xf6, 0x2a};
    std::copy_n(dimensions, sizeof dimensions, oversized.begin() + 16);
    std::copy_n(checksum, sizeof checksum, oversized.begin() + 29);
    write_fixture(bad, oversized.data(), oversized.size());
    require_error<std::runtime_error>([&] { load_image(bad.u8string()); }, "pixel limit");
    auto zero_width = fixtures::rgba_png;
    constexpr std::uint8_t zero_checksum[]{0x76, 0x43, 0xdd, 0x19};
    zero_width[19] = 0;
    std::copy_n(zero_checksum, sizeof zero_checksum, zero_width.begin() + 29);
    write_fixture(bad, zero_width.data(), zero_width.size());
    require_error<std::runtime_error>([&] { load_image(bad.u8string()); }, "invalid or corrupted");
    write_fixture(bad, fixtures::gray_jpeg.data(), fixtures::gray_jpeg.size() - 1);
    require_error<std::runtime_error>([&] { load_image(bad.u8string()); }, "corrupted JPEG");
    constexpr std::uint8_t broken_jpeg[]{0xff, 0xd8, 0xff, 0xd9};
    write_fixture(bad, broken_jpeg, sizeof broken_jpeg);
    require_error<std::runtime_error>([&] { load_image(bad.u8string()); }, "invalid or corrupted");

    const auto unsupported = dir / "unsupported.png";
    constexpr std::uint8_t gif_header[]{'G', 'I', 'F', '8', '9', 'a'};
    write_fixture(unsupported, gif_header, sizeof gif_header);
    require_error<std::runtime_error>([&] { load_image(unsupported.u8string()); }, "unsupported");
    require_error<std::runtime_error>([&] { save_image((dir / "no-parent" / "out.png").u8string(), tiny); },
                                      "cannot open output");
#ifdef __linux__
    if (fs::exists("/dev/full")) {
        require_error<std::runtime_error>([&] { save_image("/dev/full", tiny); }, "failed to write");
    }
#endif

    require_error<std::invalid_argument>([&] { save_image(saved.u8string(), Image{1, 1, {1, 2}}); }, "pixel buffer");
    require_error<std::invalid_argument>([] { image_byte_count(0, 1); }, "positive");
    require_error<std::length_error>([] { image_byte_count(4001, 4000); }, "pixel limit");
    const auto huge = std::numeric_limits<std::size_t>::max();
    require_error<std::length_error>([&] { image_byte_count(huge, huge); }, "image");
    require(image_byte_count(4000, 4000) == 48'000'000, "exact pixel limit");
}
} // namespace

int main(int argc, char** argv) {
    try {
        require(argc == 2, "usage: test_image WORK_DIRECTORY");
        run(argv[1]);
        std::cout << "Image I/O checks passed\n";
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
