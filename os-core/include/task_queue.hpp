#pragma once

#include <pthread.h>

#include <cstddef>
#include <exception>
#include <functional>
#include <queue>

namespace pixelforge {

struct TileMetrics;

class TaskQueue {
public:
    using Task = std::function<void()>;

    TaskQueue();
    ~TaskQueue();
    TaskQueue(const TaskQueue&) = delete;
    TaskQueue& operator=(const TaskQueue&) = delete;

    // Throws std::invalid_argument for an empty callback and std::logic_error
    // after close().
    void submit(Task task);

    // Returns false when closed and drained. Each successful claim must be
    // matched by exactly one call to complete(), even when the callback throws.
    bool wait_pop(Task& task);
    void complete(std::exception_ptr failure = {}) noexcept;

    // Waits for every queued and claimed task. One waiter consumes the first
    // recorded exception, if any.
    void wait_idle();
    TileMetrics metrics();
    void close() noexcept;

private:
    pthread_mutex_t mutex_;
    pthread_cond_t work_available_;
    pthread_cond_t idle_;
    std::queue<Task> tasks_;
    std::size_t active_ = 0;
    std::size_t total_ = 0;
    std::size_t completed_ = 0;
    bool batch_finished_ = false;
    bool closed_ = false;
    std::exception_ptr failure_;
};

}  // namespace pixelforge
