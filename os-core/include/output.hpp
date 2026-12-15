#pragma once

#include "image.hpp"

#include <string>

namespace pixelforge {

using ImageWriter = void (*)(const std::string&, const Image&);
using RenameFile = int (*)(const char*, const char*);

// Write a complete image beside the destination, then atomically publish it.
// A failed writer or rename leaves any existing destination untouched.
void publish_image(const std::string& destination, const Image& image,
                  ImageWriter writer = save_image, RenameFile rename_file = nullptr);

} // namespace pixelforge
