#include "thread_pool.hpp"

#include <pthread.h>

#include <array>
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <iostream>
#include <mutex>
#include <stdexcept>
#include <string_view>

using pixelforge::ThreadPool;

namespace {

void check_parallel_workers()
{
    std::mutex mutex;
    std::condition_variable ready;
    std::array<pthread_t, 2> workers{};
    std::size_t arrived = 0;
    ThreadPool pool(2);

    for (std::size_t index = 0; index < workers.size(); ++index) {
        pool.submit([&, index] {
            std::unique_lock<std::mutex> lock(mutex);
            workers[index] = pthread_self();
            ++arrived;
            ready.notify_all();
            if (!ready.wait_for(lock, std::chrono::seconds(5), [&] { return arrived == workers.size(); })) {
                throw std::runtime_error("two workers did not execute concurrently");
            }
        });
    }
    pool.wait_idle();
    if (pthread_equal(workers[0], workers[1]) ||
        pthread_equal(workers[0], pthread_self()) || pthread_equal(workers[1], pthread_self())) {
        throw std::runtime_error("expected two distinct worker threads");
    }
}

void check_failure_and_shutdown()
{
    std::atomic<int> completed{0};
    ThreadPool pool(1);
    pool.submit([] { throw std::runtime_error("first batch failure"); });
    pool.submit([] { throw std::logic_error("later batch failure"); });
    pool.submit([&] { ++completed; });
    try {
        pool.wait_idle();
        throw std::logic_error("worker failure was lost");
    } catch (const std::runtime_error& error) {
        if (error.what() != std::string_view("first batch failure") || completed != 1) {
            throw;
        }
    }

    pool.submit([&] { ++completed; });
    pool.wait_idle();
    if (completed != 2) throw std::runtime_error("new batch did not finish");

    for (int count = 0; count < 8; ++count) pool.submit([&] { ++completed; });
    pool.shutdown();
    if (completed != 10) throw std::runtime_error("shutdown skipped submitted work");
}

} // namespace

int main()
{
    try {
        check_parallel_workers();
        check_failure_and_shutdown();
        std::cout << "Distinct concurrent Pthreads, failure settlement, batch reuse, and shutdown passed\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
