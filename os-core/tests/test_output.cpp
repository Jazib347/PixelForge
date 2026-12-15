#include "output.hpp"

#include <cerrno>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <random>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

using namespace pixelforge;
namespace fs = std::filesystem;

namespace {
std::string read_file(const fs::path& path)
{
    std::ifstream input(path, std::ios::binary);
    return {std::istreambuf_iterator<char>(input), std::istreambuf_iterator<char>()};
}

void write_complete(const std::string& path, const Image&)
{
    std::ofstream output(path, std::ios::binary | std::ios::trunc);
    output << "complete image bytes";
    if (!output) throw std::runtime_error("injected writer failed");
}

void write_partial_then_fail(const std::string& path, const Image&)
{
    std::ofstream output(path, std::ios::binary | std::ios::trunc);
    output << "partial";
    throw std::runtime_error("injected writer failure");
}

void write_empty(const std::string& path, const Image&)
{
    std::ofstream output(path, std::ios::binary | std::ios::trunc);
}

int fail_rename(const char*, const char*)
{
    errno = EIO;
    return -1;
}

void require(bool condition, const char* message)
{
    if (!condition) throw std::runtime_error(message);
}

std::size_t temporary_count(const fs::path& directory)
{
    std::size_t count = 0;
    constexpr std::string_view prefix = ".pixelforge-output-";
    for (const auto& entry : fs::directory_iterator(directory)) {
        const auto name = entry.path().filename().string();
        if (name.compare(0, prefix.size(), prefix) == 0) ++count;
    }
    return count;
}
}

int main()
{
    const auto nonce = std::chrono::steady_clock::now().time_since_epoch().count();
    std::random_device random;
    fs::path directory;
    bool created = false;
    for (int attempt = 0; attempt < 20 && !created; ++attempt) {
        directory = fs::temp_directory_path() /
                    ("pixelforge-output-test-" + std::to_string(nonce) + "-" +
                     std::to_string(random()));
        std::error_code error;
        created = fs::create_directory(directory, error);
        if (error && error != std::errc::file_exists) {
            std::cerr << "could not create output test directory: " << error.message() << '\n';
            return 1;
        }
    }
    if (!created) {
        std::cerr << "could not create unique output test directory\n";
        return 1;
    }
    try {
        const auto destination = directory / "result.png";
        {
            std::ofstream old(destination, std::ios::binary);
            old << "old result";
        }
        const Image image{1, 1, std::vector<std::uint8_t>{1, 2, 3}};

        bool writer_failed = false;
        try {
            publish_image(destination.string(), image, write_partial_then_fail);
        } catch (const std::runtime_error&) {
            writer_failed = true;
        }
        require(writer_failed, "injected writer failure was not returned");
        require(read_file(destination) == "old result", "writer failure replaced existing output");
        require(temporary_count(directory) == 0, "writer failure left a temporary file");

        bool empty_rejected = false;
        try {
            publish_image(destination.string(), image, write_empty);
        } catch (const std::runtime_error&) {
            empty_rejected = true;
        }
        require(empty_rejected, "empty writer output was accepted");
        require(read_file(destination) == "old result", "empty output replaced existing file");
        require(temporary_count(directory) == 0, "empty output left a temporary file");

        bool rename_failed = false;
        try {
            publish_image(destination.string(), image, write_complete, fail_rename);
        } catch (const std::system_error&) {
            rename_failed = true;
        }
        require(rename_failed, "injected rename failure was not returned");
        require(read_file(destination) == "old result", "rename failure replaced existing output");
        require(temporary_count(directory) == 0, "rename failure left a temporary file");

        fs::remove(destination);
        publish_image(destination.string(), image, write_complete);
        require(read_file(destination) == "complete image bytes", "successful output not published");
        require(temporary_count(directory) == 0, "successful publish left a temporary file");
        fs::remove_all(directory);
        std::cout << "Atomic output publication, failure cleanup, and preservation passed\n";
        return 0;
    } catch (const std::exception& error) {
        std::error_code ignored;
        fs::remove_all(directory, ignored);
        std::cerr << error.what() << '\n';
        return 1;
    }
}
