#ifdef NDEBUG
#undef NDEBUG
#endif

#include "thread_pool.hpp"

#include <array>
#include <atomic>
#include <cassert>
#include <cerrno>
#include <chrono>
#include <future>
#include <stdexcept>
#include <string>
#include <system_error>
#include <thread>

using pixelforge::ThreadPool;
using namespace std::chrono_literals;

#ifdef PIXELFORGE_TEST_CREATE_FAILURE
namespace {

int remaining_creates = -1;
int successful_creates = 0;
int successful_joins = 0;

}  // namespace

extern "C" int __real_pthread_create(pthread_t*, const pthread_attr_t*,
                                    void* (*)(void*), void*);
extern "C" int __wrap_pthread_create(pthread_t* thread, const pthread_attr_t* attributes,
                                    void* (*entry)(void*), void* argument) {
    if (remaining_creates == 0) {
        return EAGAIN;
    }
    const int result = __real_pthread_create(thread, attributes, entry, argument);
    if (remaining_creates > 0 && result == 0) {
        --remaining_creates;
        ++successful_creates;
    }
    return result;
}

extern "C" int __real_pthread_join(pthread_t, void**);
extern "C" int __wrap_pthread_join(pthread_t thread, void** result_pointer) {
    const int result = __real_pthread_join(thread, result_pointer);
    if (remaining_creates == 0 && result == 0) {
        ++successful_joins;
    }
    return result;
}
#endif

namespace {

void check_batches(std::size_t worker_count) {
    ThreadPool pool(worker_count);
    pool.wait_idle();
    for (int batch = 0; batch < 8; ++batch) {
        std::array<std::atomic<int>, 1024> visits;
        for (auto& visit : visits) {
            visit.store(0, std::memory_order_relaxed);
        }
        auto submit_range = [&](std::size_t begin, std::size_t end) {
            for (std::size_t id = begin; id < end; ++id) {
                pool.submit([&, id] { visits[id].fetch_add(1, std::memory_order_relaxed); });
            }
        };
        std::thread producer([&] { submit_range(0, visits.size() / 2); });
        submit_range(visits.size() / 2, visits.size());
        producer.join();
        pool.wait_idle();
        for (auto& visit : visits) {
            assert(visit.load(std::memory_order_relaxed) == 1);
        }
    }
}

void check_active_work_and_concurrency() {
    ThreadPool pool(2);
    std::promise<void> first_started;
    std::promise<void> second_started;
    std::promise<void> release;
    auto gate = release.get_future().share();
    pool.submit([&] { first_started.set_value(); gate.wait(); });
    pool.submit([&] { second_started.set_value(); gate.wait(); });
    first_started.get_future().wait();
    second_started.get_future().wait();

    std::promise<void> waiter_started;
    auto waiter = std::async(std::launch::async, [&] {
        waiter_started.set_value();
        pool.wait_idle();
    });
    waiter_started.get_future().wait();
    assert(waiter.wait_for(25ms) == std::future_status::timeout);
    release.set_value();
    waiter.get();
}

void check_failure_and_reset() {
    ThreadPool pool(1);
    int finished = 0;
    pool.submit([] { throw std::runtime_error("first failure"); });
    pool.submit([] { throw std::runtime_error("second failure"); });
    pool.submit([&] { ++finished; });
    try {
        pool.wait_idle();
        assert(false);
    } catch (const std::runtime_error& error) {
        assert(std::string(error.what()) == "first failure");
    }
    assert(finished == 1);
    pool.wait_idle();
    pool.submit([&] { ++finished; });
    pool.wait_idle();
    assert(finished == 2);

    pool.submit([&] { pool.wait_idle(); });
    try {
        pool.wait_idle();
        assert(false);
    } catch (const std::logic_error&) {
    }
    pool.submit([&] { pool.shutdown(); });
    try {
        pool.wait_idle();
        assert(false);
    } catch (const std::logic_error&) {
    }
}

void check_shutdown() {
    std::array<int, 512> visits{};
    {
        ThreadPool pool(1);
        std::promise<void> release;
        auto gate = release.get_future();
        pool.submit([&] { gate.wait(); });
        for (auto& visit : visits) {
            pool.submit([&visit] { ++visit; });
        }
        auto closer = std::async(std::launch::async, [&] { pool.shutdown(); });
        // Keep the worker blocked while a concurrent submit races with close.
        // The test runner enforces the timeout if closure never happens.
        while (true) {
            try {
                pool.submit([] {});
                std::this_thread::sleep_for(1ms);
            } catch (const std::logic_error&) {
                break;
            }
        }
        assert(closer.wait_for(0ms) == std::future_status::timeout);
        release.set_value();
        closer.get();
        pool.shutdown();
        pool.wait_idle();
    }
    for (int visit : visits) {
        assert(visit == 1);
    }
    int destructor_visits = 0;
    {
        ThreadPool pool(1);
        pool.submit([&] { ++destructor_visits; });
    }
    assert(destructor_visits == 1);
}

}  // namespace

int main() {
    try {
        ThreadPool pool(0);
        assert(false);
    } catch (const std::invalid_argument&) {
    }
    check_active_work_and_concurrency();
    check_batches(1);
    check_batches(4);
    check_failure_and_reset();
    check_shutdown();
#ifdef PIXELFORGE_TEST_CREATE_FAILURE
    remaining_creates = 2;
    try {
        ThreadPool pool(4);
        assert(false);
    } catch (const std::system_error& error) {
        assert(error.code().value() == EAGAIN);
    }
    remaining_creates = -1;
    assert(successful_creates == 2);
    assert(successful_joins == 2);
#endif
}
