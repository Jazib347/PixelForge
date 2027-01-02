#pragma once

#include <cstddef>
#include <functional>
#include <memory>

namespace pixelforge {

struct TileMetrics {
    std::size_t tiles_total = 0;
    std::size_t tiles_completed = 0;
};

class ThreadPool {
public:
    explicit ThreadPool(std::size_t threads);
    // Drain and join on scope exit, including when submit or wait_idle throws.
    ~ThreadPool() noexcept;
    ThreadPool(const ThreadPool&) = delete;
    ThreadPool& operator=(const ThreadPool&) = delete;

    void submit(std::function<void()> task);
    // Wait for queued and active work, then consume and rethrow the first failure.
    void wait_idle();
    // After wait_idle (including a throw), the snapshot stays valid until
    // the first accepted task of the next batch.
    TileMetrics metrics() const;
    void shutdown();

private:
    struct State;
    std::unique_ptr<State> state_;
};

} // namespace pixelforge
