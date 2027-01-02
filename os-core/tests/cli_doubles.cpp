#include "filters.hpp"
#include "thread_pool.hpp"

#include <algorithm>
#include <exception>
#include <fstream>
#include <stdexcept>

namespace pixelforge {

// Isolated controller tests use a fixed 5x3 fixture serialization.
Image load_image(const std::string& path)
{
    Image image{5, 3, std::vector<std::uint8_t>(45)};
    std::ifstream file(path, std::ios::binary);
    if (!file.read(reinterpret_cast<char*>(image.pixels.data()), 45)) {
        throw std::runtime_error("fixture could not be read");
    }
    return image;
}

void save_image(const std::string& path, const Image& image)
{
    std::ofstream file(path, std::ios::binary);
    file.write(reinterpret_cast<const char*>(image.pixels.data()), 45);
    file.close();
    if (!file) {
        throw std::runtime_error("fixture could not be written");
    }
}

std::vector<Tile> make_tiles(std::size_t width, std::size_t height, std::size_t side)
{
    std::vector<Tile> tiles;
    for (std::size_t y = 0; y < height;) {
        const auto bottom = y + std::min(side, height - y);
        for (std::size_t x = 0; x < width;) {
            const auto right = x + std::min(side, width - x);
            tiles.push_back({x, y, right, bottom});
            x = right;
        }
        y = bottom;
    }
    return tiles;
}

struct ThreadPool::State {
    TileMetrics counts;
    bool finished = false;
    std::vector<std::function<void()>> tasks;
};

ThreadPool::ThreadPool(std::size_t) : state_(std::make_unique<State>()) {}

ThreadPool::~ThreadPool() noexcept
{
    shutdown();
}

void ThreadPool::submit(std::function<void()> task)
{
    state_->tasks.push_back(std::move(task));
    if (state_->finished) state_->counts = {};
    state_->finished = false;
    ++state_->counts.tiles_total;
}

void ThreadPool::wait_idle()
{
    std::exception_ptr failure;
    for (auto& task : state_->tasks) {
        try {
            task();
            ++state_->counts.tiles_completed;
        } catch (...) {
            if (!failure) failure = std::current_exception();
        }
    }
    state_->tasks.clear();
    state_->finished = true;
    if (failure) std::rethrow_exception(failure);
}

TileMetrics ThreadPool::metrics() const
{
    return state_->counts;
}

void ThreadPool::shutdown()
{
    try {
        wait_idle();
    } catch (...) {
        // The controller checks errors from wait_idle before attempting to save.
    }
}

void blur(const Image&, Image&, const Tile&) { throw std::logic_error("fake blur"); }
void sharpen(const Image&, Image&, const Tile&) { throw std::logic_error("fake sharpen"); }
void sobel(const Image&, Image&, const Tile&) { throw std::runtime_error("injected tile failure"); }

} // namespace pixelforge
