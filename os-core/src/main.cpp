#include "cli.hpp"
#include "filters.hpp"
#include "thread_pool.hpp"

#include <array>
#include <charconv>
#include <chrono>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string_view>

namespace pixelforge {
namespace {

constexpr std::string_view usage =
    "Usage: pixelforge --input PATH --output PATH --filter NAME --threads N --tile-size N\n"
    "  --input PATH    Image to load\n"
    "  --output PATH   File to write after successful processing\n"
    "  --filter NAME   grayscale, blur, sharpen, or sobel\n"
    "  --threads N     Number of worker threads (positive integer)\n"
    "  --tile-size N   Tile side length in pixels (positive integer)\n"
    "  --help          Show this help and exit\n";

struct Options {
    std::string input;
    std::string output;
    Filter filter;
    std::size_t threads;
    std::size_t tile_size;
};

std::size_t positive_integer(std::string_view value, std::string_view option)
{
    std::size_t number = 0;
    const auto end = value.data() + value.size();
    const auto result = std::from_chars(value.data(), end, number);
    if (result.ec != std::errc{} || result.ptr != end || number == 0) {
        throw std::invalid_argument(std::string(option) + " must be a positive integer");
    }
    return number;
}

Filter parse_filter(std::string_view name)
{
    if (name == "grayscale") return grayscale;
    if (name == "blur") return blur;
    if (name == "sharpen") return sharpen;
    if (name == "sobel") return sobel;
    throw std::invalid_argument("unsupported filter '" + std::string(name) + "'");
}

Options parse_options(int argc, const char* const argv[])
{
    constexpr std::array<std::string_view, 5> names{
        "--input", "--output", "--filter", "--threads", "--tile-size"};
    std::array<std::string_view, names.size()> values{};

    for (int arg = 1; arg < argc; arg += 2) {
        const std::string_view option(argv[arg]);
        std::size_t index = 0;
        while (index < names.size() && names[index] != option) {
            ++index;
        }
        if (index == names.size()) {
            throw std::invalid_argument("unknown option '" + std::string(option) + "'");
        }
        if (!values[index].empty()) {
            throw std::invalid_argument("duplicate option " + std::string(option));
        }
        if (arg + 1 == argc || argv[arg + 1][0] == '\0' ||
            std::string_view(argv[arg + 1]).substr(0, 2) == "--") {
            throw std::invalid_argument("missing value for " + std::string(option));
        }
        values[index] = argv[arg + 1];
    }
    for (std::size_t index = 0; index < names.size(); ++index) {
        if (values[index].empty()) {
            throw std::invalid_argument("missing required option " + std::string(names[index]));
        }
    }
    return {std::string(values[0]), std::string(values[1]), parse_filter(values[2]),
            positive_integer(values[3], names[3]), positive_integer(values[4], names[4])};
}

} // namespace

int run_cli(int argc, const char* const argv[], std::ostream& output, std::ostream& errors)
{
    if (argc == 2 && std::string_view(argv[1]) == "--help") {
        output << usage;
        return 0;
    }

    Options options{};
    try {
        options = parse_options(argc, argv);
    } catch (const std::exception& error) {
        errors << "Argument error: " << error.what() << ". See --help.\n";
        return 2;
    }

    const char* stage = "Image load";
    try {
        const Image source = load_image(options.input);
        if (source.width == 0 || source.height == 0 ||
            source.width > source.pixels.size() / 3 / source.height ||
            source.pixels.size() != source.width * source.height * 3) {
            throw std::runtime_error("decoder returned invalid RGB dimensions or storage");
        }

        stage = "Job setup";
        Image destination{source.width, source.height,
                          std::vector<std::uint8_t>(source.pixels.size())};
        const auto tiles = make_tiles(source.width, source.height, options.tile_size);
        std::chrono::steady_clock::duration elapsed;
        {
            // The pool dies before either buffer on both success and failure.
            stage = "Worker pool startup";
            ThreadPool pool(options.threads);
            stage = "Worker processing";
            const auto start = std::chrono::steady_clock::now();
            for (const Tile& tile : tiles) {
                pool.submit([&, tile] { options.filter(source, destination, tile); });
            }
            pool.wait_idle();
            elapsed = std::chrono::steady_clock::now() - start;
        }

        stage = "Image write";
        save_image(options.output, destination);
        const std::chrono::duration<double, std::milli> milliseconds = elapsed;
        output << "Processed " << source.width << 'x' << source.height
               << " using " << options.threads << " thread(s) in "
               << std::fixed << std::setprecision(3) << milliseconds.count() << " ms\n";
        return 0;
    } catch (const std::exception& error) {
        errors << stage << " failed: " << error.what() << '\n';
    } catch (...) {
        errors << stage << " failed: unknown error\n";
    }
    return 1;
}

} // namespace pixelforge

#ifndef PIXELFORGE_TEST_CLI
int main(int argc, char* argv[])
{
    return pixelforge::run_cli(argc, argv, std::cout, std::cerr);
}
#endif
