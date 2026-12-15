#include "image_validation.hpp"

#define STBI_ONLY_PNG
#define STBI_ONLY_JPEG
#define STBI_NO_STDIO
#define STB_IMAGE_IMPLEMENTATION
#include "../third_party/stb/stb_image.h"

#define STBI_WRITE_NO_STDIO
#define STB_IMAGE_WRITE_IMPLEMENTATION
#include "../third_party/stb/stb_image_write.h"

#include <algorithm>
#include <array>
#include <filesystem>
#include <fstream>
#include <memory>
#include <stdexcept>
#include <string>

#ifdef __linux__
#include <cerrno>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
#endif

namespace pixelforge {
namespace {

using detail::rgb_channels;

constexpr std::streamoff max_encoded_bytes = 128 * 1024 * 1024;
constexpr std::array<std::uint8_t, 8> png_signature{137, 80, 78, 71, 13, 10, 26, 10};

std::runtime_error file_error(const std::filesystem::path& path, const std::string& message) {
    return std::runtime_error(path.u8string() + ": " + message);
}

std::size_t checked_input_size(const std::filesystem::path& path, std::streamoff size) {
    if (size < 0) {
        throw file_error(path, "cannot determine input file size");
    }
    if (size == 0) {
        throw file_error(path, "input file is empty");
    }
    if (size > max_encoded_bytes) {
        throw file_error(path, "encoded input exceeds 128 MiB");
    }
    return static_cast<std::size_t>(size);
}

std::vector<std::uint8_t> read_image_file(const std::filesystem::path& path) {
#ifdef __linux__
    // A FIFO must not block open. Validate and read the same open file even if renamed.
    const int fd = ::open(path.c_str(), O_RDONLY | O_NONBLOCK | O_CLOEXEC | O_NOCTTY);
    if (fd < 0) {
        throw file_error(path, "cannot open input file");
    }
    struct CloseOnExit {
        int fd;
        ~CloseOnExit() { ::close(fd); }
    } close_input{fd};

    struct stat info{};
    if (::fstat(fd, &info) < 0) {
        throw file_error(path, "cannot determine input file size");
    }
    if (!S_ISREG(info.st_mode)) {
        throw file_error(path, "input path must name a regular file");
    }

    std::vector<std::uint8_t> bytes(checked_input_size(path, info.st_size));
    std::size_t offset = 0;
    while (offset < bytes.size()) {
        const auto count = ::read(fd, bytes.data() + offset, bytes.size() - offset);
        if (count < 0 && errno == EINTR) {
            continue;
        }
        if (count <= 0) {
            throw file_error(path, "failed to read input file");
        }
        offset += static_cast<std::size_t>(count);
    }
#else
    std::error_code status_error;
    const auto status = std::filesystem::status(path, status_error);
    if (status_error || !std::filesystem::exists(status)) {
        throw file_error(path, "cannot open input file");
    }
    if (!std::filesystem::is_regular_file(status)) {
        throw file_error(path, "input path must name a regular file");
    }
    std::ifstream input(path, std::ios::binary | std::ios::ate);
    if (!input) {
        throw file_error(path, "cannot open input file");
    }
    std::vector<std::uint8_t> bytes(checked_input_size(path, input.tellg()));
    input.seekg(0);
    if (!input.read(reinterpret_cast<char*>(bytes.data()), static_cast<std::streamsize>(bytes.size()))) {
        throw file_error(path, "failed to read input file");
    }
#endif
    return bytes;
}

std::uint32_t read_big_endian(const std::uint8_t* bytes) {
    return (std::uint32_t{bytes[0]} << 24) | (std::uint32_t{bytes[1]} << 16)
        | (std::uint32_t{bytes[2]} << 8) | std::uint32_t{bytes[3]};
}

constexpr auto make_crc_table() {
    std::array<std::uint32_t, 256> table{};
    for (std::uint32_t value = 0; value < table.size(); ++value) {
        std::uint32_t crc = value;
        for (int bit = 0; bit < 8; ++bit) {
            crc = (crc >> 1) ^ ((crc & 1u) ? 0xedb88320u : 0u);
        }
        table[value] = crc;
    }
    return table;
}

// stb decodes PNG pixels. Check chunk integrity here as stb can ignore CRCs.
void validate_png_chunks(const std::vector<std::uint8_t>& bytes,
                         const std::filesystem::path& path) {
    constexpr auto crc_table = make_crc_table();
    constexpr std::size_t chunk_overhead = 12; // Length, type and CRC.
    std::size_t offset = png_signature.size();
    while (bytes.size() - offset >= chunk_overhead) {
        const auto size = static_cast<std::size_t>(read_big_endian(bytes.data() + offset));
        if (size > bytes.size() - offset - chunk_overhead) {
            break;
        }
        const auto* type = bytes.data() + offset + 4;
        std::uint32_t crc = 0xffffffffu;
        for (std::size_t i = 0; i < size + 4; ++i) {
            crc = (crc >> 8) ^ crc_table[(crc ^ type[i]) & 0xffu];
        }
        if ((crc ^ 0xffffffffu) != read_big_endian(type + 4 + size)) {
            throw file_error(path, "corrupted PNG (chunk checksum mismatch)");
        }
        offset += size + chunk_overhead;
        if (read_big_endian(type) == 0x49454e44u) { // IEND
            if (size == 0 && offset == bytes.size()) {
                return;
            }
            throw file_error(path, "corrupted PNG (invalid end chunk)");
        }
    }
    throw file_error(path, "corrupted PNG (missing complete end chunk)");
}

std::runtime_error decode_error(const std::filesystem::path& path) {
    const char* reason = stbi_failure_reason();
    return file_error(path, std::string("invalid or corrupted image (")
                            + (reason ? reason : "decoder failed") + ")");
}

void write_png_bytes(void* context, void* bytes, int count) {
    auto& output = *static_cast<std::ofstream*>(context);
    output.write(static_cast<const char*>(bytes), count);
}

} // namespace

Image load_image(const std::string& filename) {
    const auto path = std::filesystem::u8path(filename);
    const auto bytes = read_image_file(path);
    const bool png = bytes.size() >= png_signature.size()
        && std::equal(png_signature.begin(), png_signature.end(), bytes.begin());
    const bool jpeg = bytes.size() >= 2 && bytes[0] == 0xff && bytes[1] == 0xd8;
    if (!png && !jpeg) {
        throw file_error(path, "unsupported image format (expected PNG or JPEG)");
    }
    if (png) {
        validate_png_chunks(bytes, path);
    } else if (bytes.size() < 4 || bytes[bytes.size() - 2] != 0xff || bytes.back() != 0xd9) {
        throw file_error(path, "corrupted JPEG (missing end marker)");
    }

    const auto length = static_cast<int>(bytes.size()); // Bounded by max_encoded_bytes.
    int header_width = 0;
    int header_height = 0;
    if (!stbi_info_from_memory(bytes.data(), length, &header_width, &header_height, nullptr)) {
        throw decode_error(path);
    }
    if (header_width <= 0 || header_height <= 0) {
        throw file_error(path, "image dimensions must be positive");
    }
    Image image{static_cast<std::size_t>(header_width), static_cast<std::size_t>(header_height), {}};
    std::size_t byte_count;
    try {
        byte_count = detail::image_byte_count(image.width, image.height);
    } catch (const std::logic_error& error) {
        throw file_error(path, error.what());
    }
    int width = 0;
    int height = 0;
    const std::unique_ptr<stbi_uc, decltype(&stbi_image_free)> decoded(
        stbi_load_from_memory(bytes.data(), length, &width, &height, nullptr, rgb_channels),
        stbi_image_free);
    if (!decoded) {
        throw decode_error(path);
    }
    if (width <= 0 || height <= 0) {
        throw file_error(path, "decoded image dimensions must be positive");
    }
    if (width != header_width || height != header_height) {
        throw file_error(path, "decoded dimensions differ from the image header");
    }
    image.pixels.assign(decoded.get(), decoded.get() + byte_count);
    return image;
}

void save_image(const std::string& filename, const Image& image) {
    detail::validate_image(image);
    const auto path = std::filesystem::u8path(filename);
    std::ofstream output(path, std::ios::binary);
    if (!output) {
        throw file_error(path, "cannot open output file for writing");
    }
    // The pixel limit keeps each dimension and the RGB row stride within int.
    const auto width = static_cast<int>(image.width);
    const auto height = static_cast<int>(image.height);
    const int encoded = stbi_write_png_to_func(write_png_bytes, &output, width,
        height, rgb_channels, image.pixels.data(), width * rgb_channels);
    output.close(); // A buffered write can fail as late as close().
    if (!output) {
        throw file_error(path, "failed to write PNG output");
    }
    if (!encoded) {
        throw file_error(path, "PNG encoding failed");
    }
}

} // namespace pixelforge
