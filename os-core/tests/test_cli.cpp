#include "cli.hpp"
#include "image.hpp"

#include <filesystem>
#include <iostream>
#include <random>
#include <sstream>
#include <stdexcept>

namespace fs = std::filesystem;
using pixelforge::Image;

namespace {

struct TempDirectory {
    fs::path path;

    TempDirectory()
    {
        const auto parent = fs::temp_directory_path();
        std::random_device random;
        for (int attempt = 0; attempt < 16; ++attempt) {
            path = parent / ("pixelforge-test-" + std::to_string(random()));
            if (fs::create_directory(path)) return;
        }
        throw std::runtime_error("could not create a unique test directory");
    }

    ~TempDirectory()
    {
        std::error_code error;
        fs::remove_all(path, error);
    }
};

struct Result {
    int status;
    std::string output;
    std::string errors;
};

void require(bool condition, const std::string& message)
{
    if (!condition) throw std::runtime_error(message);
}

Result run(const std::vector<std::string>& args)
{
    std::vector<const char*> argv{"pixelforge"};
    for (const auto& arg : args) argv.push_back(arg.c_str());
    std::ostringstream output, errors;
    const int status = pixelforge::run_cli(static_cast<int>(argv.size()), argv.data(), output, errors);
    return {status, output.str(), errors.str()};
}

std::vector<std::string> job(const fs::path& input, const fs::path& output,
                             const std::string& filter = "grayscale",
                             const std::string& threads = "2", const std::string& tile = "2")
{
    return {"--input", input.string(), "--output", output.string(), "--filter", filter,
            "--threads", threads, "--tile-size", tile};
}

void expect_failure(const Result& result, int status, const std::string& message)
{
    require(result.status == status && result.output.empty() &&
            result.errors.find(message) != std::string::npos,
            "expected failure containing '" + message + "', got " +
            std::to_string(result.status) + " with " + result.errors + result.output);
}

} // namespace

int main()
{
    try {
        TempDirectory directory;
        const auto input = directory.path / "input image.png";
        const auto output = directory.path / "output image.png";
        const auto missing = directory.path / "missing.png";

        const auto help = run({"--help"});
        require(help.status == 0 && help.errors.empty(), "help failed");
        for (auto word : {"Usage", "--input", "--output", "--filter", "--threads", "--tile-size",
                          "--help", "grayscale", "blur", "sharpen", "sobel"}) {
            require(help.output.find(word) != std::string::npos, std::string("help omits ") + word);
        }
        expect_failure(run({}), 2, "missing required option --input");
        expect_failure(run({"--input", "a"}), 2, "missing required option --output");
        expect_failure(run({"--input"}), 2, "missing value for --input");
        expect_failure(run({"--input", "--output"}), 2, "missing value for --input");
        expect_failure(run({"--input", ""}), 2, "missing value for --input");
        expect_failure(run({"--unknown", "value"}), 2, "unknown option");
        expect_failure(run({"--input", "a", "--input", "b"}), 2, "duplicate option");
        expect_failure(run(job(input, output, "sepia")), 2, "unsupported filter");
        for (auto invalid : {"junk", "2x", "0", "-1", "99999999999999999999999999999"}) {
            expect_failure(run(job(input, output, "grayscale", invalid)), 2, "--threads must");
            expect_failure(run(job(input, output, "grayscale", "2", invalid)), 2, "--tile-size must");
        }
        expect_failure(run(job(missing, output)), 1, "Image load failed");
        require(!fs::exists(output), "invalid request created an output");

        Image image{5, 3, {}};
        const std::vector<std::uint8_t> colors{0, 0, 0, 255, 255, 255, 255, 0, 0, 0, 255, 0, 0, 0, 255};
        for (int row = 0; row < 3; ++row) {
            image.pixels.insert(image.pixels.end(), colors.begin(), colors.end());
        }
        pixelforge::save_image(input.string(), image);
        expect_failure(run(job(input, directory.path / "absent" / "result.png")), 1, "Image write failed");

        const auto success = run(job(input, output));
        require(success.status == 0 && success.errors.empty(), "processing failed: " + success.errors);
        require(success.output.find("5x3 using 2 thread(s)") != std::string::npos &&
                success.output.find(" ms") != std::string::npos, "missing job summary");
        const auto decoded = pixelforge::load_image(output.string());
        require(decoded.width == 5 && decoded.height == 3, "wrong output dimensions");
        std::vector<std::uint8_t> expected;
        for (int row = 0; row < 3; ++row) {
            for (std::uint8_t gray : {0, 255, 77, 149, 29}) expected.insert(expected.end(), 3, gray);
        }
        require(decoded.pixels == expected, "wrong decoded grayscale values");
        require(pixelforge::load_image(input.string()).pixels == image.pixels, "input file changed");

#ifdef PIXELFORGE_ISOLATED_TEST
        expect_failure(run(job(input, missing, "sobel")), 1, "injected tile failure");
        require(!fs::exists(missing), "worker failure created an output");
        expect_failure(run(job(input, output, "sobel")), 1, "Worker processing failed");
        require(pixelforge::load_image(output.string()).pixels == expected,
                "worker failure overwrote an existing output");
        std::cout << "Isolated CLI validation, pipeline ordering, and failures passed\n";
#else
        for (auto filter : {"grayscale", "blur", "sharpen", "sobel"}) {
            require(run(job(input, output, filter, "1", "2")).status == 0, "one-worker run failed");
            const auto baseline = pixelforge::load_image(output.string()).pixels;
            require(run(job(input, output, filter, "4", "2")).status == 0, "four-worker run failed");
            require(pixelforge::load_image(output.string()).pixels == baseline,
                    std::string(filter) + " changed with thread count");
            require(run(job(input, output, filter, "4", "4")).status == 0, "larger-tile run failed");
            require(pixelforge::load_image(output.string()).pixels == baseline,
                    std::string(filter) + " changed with tile size");
        }
        std::cout << "Integrated CLI and decoded-pixel determinism passed\n";
#endif
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
