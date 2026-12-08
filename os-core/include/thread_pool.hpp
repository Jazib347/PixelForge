#pragma once

#include <cstddef>
#include <functional>
#include <memory>

namespace pixelforge {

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
    void shutdown();

private:
    struct State;
    std::unique_ptr<State> state_;
};

} // namespace pixelforge
