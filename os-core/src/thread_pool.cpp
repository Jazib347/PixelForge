#include "thread_pool.hpp"

#include "task_queue.hpp"

#include <cstdio>
#include <cstdlib>
#include <mutex>
#include <stdexcept>
#include <system_error>
#include <utility>
#include <vector>

namespace pixelforge {
namespace {

thread_local const void* current_pool_state = nullptr;

}  // namespace

struct ThreadPool::State {
    explicit State(std::size_t worker_count) : workers(worker_count) {
        if (worker_count == 0) {
            throw std::invalid_argument("thread pool requires at least one worker");
        }
        while (started < workers.size()) {
            const int result = pthread_create(&workers[started], nullptr, worker_entry, this);
            if (result != 0) {
                queue.close();
                join_workers();
                throw std::system_error(result, std::generic_category(), "pthread_create");
            }
            ++started;
        }
    }

    void join_workers() noexcept {
        for (std::size_t index = 0; index < started; ++index) {
            const int result = pthread_join(workers[index], nullptr);
            if (result != 0) {
                std::fprintf(stderr, "pthread_join failed with Pthreads error %d\n", result);
                std::abort();
            }
        }
        started = 0;
    }

    static void* worker_entry(void* argument) noexcept {
        auto& state = *static_cast<State*>(argument);
        current_pool_state = &state;
        for (;;) {
            std::exception_ptr failure;
            {
                TaskQueue::Task task;
                if (!state.queue.wait_pop(task)) {
                    break;
                }
                try {
                    task();
                } catch (...) {
                    failure = std::current_exception();
                }
            }
            state.queue.complete(std::move(failure));
        }
        current_pool_state = nullptr;
        return nullptr;
    }

    TaskQueue queue;
    std::mutex shutdown_mutex;
    std::vector<pthread_t> workers;
    std::size_t started = 0;
};

ThreadPool::ThreadPool(std::size_t worker_count)
    : state_(std::make_unique<State>(worker_count)) {}

ThreadPool::~ThreadPool() noexcept {
    shutdown();
}

void ThreadPool::submit(std::function<void()> task) {
    state_->queue.submit(std::move(task));
}

void ThreadPool::wait_idle() {
    if (current_pool_state == state_.get()) {
        throw std::logic_error("a worker cannot wait for its own pool");
    }
    state_->queue.wait_idle();
}

TileMetrics ThreadPool::metrics() const {
    return state_->queue.metrics();
}

void ThreadPool::shutdown() {
    if (current_pool_state == state_.get()) {
        throw std::logic_error("a worker cannot shut down its own pool");
    }
    std::lock_guard<std::mutex> lock(state_->shutdown_mutex);
    state_->queue.close();
    state_->join_workers();
}

}  // namespace pixelforge
