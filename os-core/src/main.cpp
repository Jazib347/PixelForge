#include "cli.hpp"
#include "filters.hpp"
#include "output.hpp"
#include "request_json.hpp"
#include "thread_pool.hpp"

#include <array>
#include <exception>
#include <charconv>
#include <chrono>
#include <filesystem>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string_view>
#include <utility>

namespace pixelforge {
namespace {

constexpr std::string_view usage =
    "Usage: pixelforge --input PATH --output PATH --filter NAME --threads N --tile-size N\n"
    "  --input PATH    Image to load\n"
    "  --output PATH   File to write after successful processing\n"
    "  --filter NAME   grayscale, blur, sharpen, or sobel\n"
    "  --threads N     Number of worker threads (positive integer)\n"
    "  --tile-size N   Tile side length in pixels (positive integer)\n"
    "  --json          Read one JSON request from stdin and write one JSON result\n"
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


namespace fs = std::filesystem;

struct Stage {
    const char* label;
    const char* code;
    const char* message;
};

constexpr Stage load_stage{"Image load", "IMAGE_LOAD_FAILED", "The input image could not be loaded."};
constexpr Stage setup_stage{"Job setup", "INTERNAL_ERROR", "The image processing job could not be set up."};
constexpr Stage pool_stage{"Worker pool startup", "WORKER_FAILED", "The worker pool could not start."};
constexpr Stage process_stage{"Worker processing", "WORKER_FAILED", "Image processing failed."};
constexpr Stage write_stage{"Image write", "IMAGE_WRITE_FAILED", "The output image could not be written."};

void validate_paths(const Options& options, Stage& stage)
{
    const fs::path input(options.input);
    const fs::path output(options.output);
    stage = load_stage;
    if (!fs::is_regular_file(input)) {
        throw std::runtime_error("input must be an existing regular file");
    }
    stage = write_stage;
    const auto parent = output.has_parent_path() ? output.parent_path() : fs::path(".");
    const auto output_type = fs::symlink_status(output).type();
    if (!output.has_filename() || !fs::is_directory(parent) ||
        (output_type != fs::file_type::not_found && output_type != fs::file_type::regular) ||
        (output_type == fs::file_type::regular && fs::equivalent(input, output))) {
        throw std::runtime_error("output must be a separate regular file in an existing directory");
    }
}

std::pair<std::size_t, std::size_t> process(const Options& options, JobStats& stats, Stage& stage)
{
    stage = load_stage;
    const Image source = load_image(options.input);
    if (source.width == 0 || source.height == 0 ||
        source.width > source.pixels.size() / 3 / source.height ||
        source.pixels.size() != source.width * source.height * 3) {
        throw std::runtime_error("decoder returned invalid RGB dimensions or storage");
    }

    stage = setup_stage;
    Image destination{source.width, source.height, std::vector<std::uint8_t>(source.pixels.size())};
    const auto tiles = make_tiles(source.width, source.height, options.tile_size);
    stats.tiles_total = tiles.size();
    using Clock = std::chrono::steady_clock;
    stage = pool_stage;
    ThreadPool pool(options.threads);
    stage = process_stage;
    const auto start = Clock::now();
    std::exception_ptr failure;
    try {
        // Each worker reads the same source and writes only its copied tile's rectangle.
        for (const Tile& tile : tiles) {
            pool.submit([&, tile] { options.filter(source, destination, tile); });
        }
    } catch (...) {
        failure = std::current_exception();
    }
    // Drain accepted work even when submission stopped part way through the image.
    try {
        pool.wait_idle();
    } catch (...) {
        if (!failure) failure = std::current_exception();
    }
    stats.processing_ms = std::chrono::duration<double, std::milli>(Clock::now() - start).count();
    const auto counts = pool.metrics();
    stats.tiles_completed = counts.tiles_completed;
    if (failure) std::rethrow_exception(failure);
    if (counts.tiles_total != stats.tiles_total || counts.tiles_completed != stats.tiles_total) {
        throw std::runtime_error("incomplete tile batch");
    }

    stage = write_stage;
    publish_image(options.output, destination);
    return {source.width, source.height};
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

    Stage stage = load_stage;
    try {
        JobStats stats;
        const auto [width, height] = process(options, stats, stage);
        output << "Processed " << width << 'x' << height
               << " using " << options.threads << " thread(s) in "
               << std::fixed << std::setprecision(3) << stats.processing_ms << " ms\n";
        return 0;
    } catch (const std::exception& error) {
        errors << stage.label << " failed: " << error.what() << '\n';
    } catch (...) {
        errors << stage.label << " failed: unknown error\n";
    }
    return 1;
}

int run_json(std::istream& input, std::ostream& output, std::ostream& errors)
{
    Options options{};
    JobStats stats;
    try {
        const auto request = read_json_request(input);
        options = {request.input, request.output, parse_filter(request.filter),
                   request.threads, request.tile_size};
    } catch (const std::exception& error) {
        errors << "Invalid JSON request: " << error.what() << '\n';
        write_json_result(output, stats, "INVALID_REQUEST", "The processing request is invalid.");
        return 2;
    }

    Stage stage = load_stage;
    try {
        validate_paths(options, stage);
        process(options, stats, stage);
    } catch (const std::exception& error) {
        errors << stage.label << " failed: " << error.what() << '\n';
        write_json_result(output, stats, stage.code, stage.message);
        return 1;
    } catch (...) {
        errors << stage.label << " failed: unknown error\n";
        write_json_result(output, stats, stage.code, stage.message);
        return 1;
    }
    write_json_result(output, stats);
    return 0;
}

} // namespace pixelforge

#ifndef PIXELFORGE_TEST_CLI
int main(int argc, char* argv[])
{
    if (argc == 2 && std::string_view(argv[1]) == "--json") {
        return pixelforge::run_json(std::cin, std::cout, std::cerr);
    }
    return pixelforge::run_cli(argc, argv, std::cout, std::cerr);
}
#endif
