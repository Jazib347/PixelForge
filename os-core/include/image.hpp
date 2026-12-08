#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

namespace pixelforge {

struct Image {
    std::size_t width;
    std::size_t height;
    std::vector<std::uint8_t> pixels;
};

// I/O throws on failure. The decoder returns packed RGB with alpha discarded.
Image load_image(const std::string& path);
void save_image(const std::string& path, const Image& image);

} // namespace pixelforge
