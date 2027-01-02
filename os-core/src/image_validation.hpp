#pragma once

#include "image.hpp"

#include <limits>
#include <stdexcept>

namespace pixelforge::detail {

inline constexpr int rgb_channels = 3;
// Proposed Sprint 1 default. A full RGB buffer can occupy up to 48,000,000 bytes.
inline constexpr std::size_t max_image_pixels = 16'000'000;

inline std::size_t image_byte_count(std::size_t width, std::size_t height) {
    if (width == 0 || height == 0) {
        throw std::invalid_argument("image dimensions must be positive");
    }
    if (width > std::numeric_limits<std::size_t>::max() / height / rgb_channels) {
        throw std::length_error("RGB image buffer size overflows size_t");
    }
    if (width > max_image_pixels / height) {
        throw std::length_error("image exceeds the 16,000,000-pixel limit");
    }
    return width * height * rgb_channels;
}

inline void validate_image(const Image& image) {
    if (image.pixels.size() != image_byte_count(image.width, image.height)) {
        throw std::invalid_argument("pixel buffer must contain exactly width * height * 3 bytes");
    }
}

} // namespace pixelforge::detail
