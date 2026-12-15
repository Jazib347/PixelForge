#include "thread_pool.hpp"

#include <array>
#include <atomic>
#include <cassert>
#include <future>
#include <stdexcept>

using pixelforge::ThreadPool;

void check(const ThreadPool& pool, std::size_t total, std::size_t completed) {
    const auto snapshot = pool.metrics();
    assert(snapshot.tiles_total == total);
    assert(snapshot.tiles_completed == completed);
}

int main() {
    ThreadPool pool(4);
    check(pool, 0, 0);
    for (int batch = 0; batch < 8; ++batch) {
        std::array<std::atomic<int>, 1024> visits;
        for (auto& count : visits) {
            count.store(0);
        }
        for (auto& count : visits) {
            pool.submit([&count] { ++count; });
        }
        pool.wait_idle();
        check(pool, visits.size(), visits.size());
        for (auto& count : visits) {
            assert(count.load() == 1);
        }
    }

    std::promise<void> release;
    auto gate = release.get_future();
    pool.submit([&gate] { gate.wait(); });
    check(pool, 1, 0);
    pool.submit([] { throw std::runtime_error("bad tile"); });
    pool.submit([] {});
    release.set_value();
    try {
        pool.wait_idle();
        assert(false);
    } catch (const std::runtime_error&) {
        check(pool, 3, 2);
    }
    pool.submit([] {});
    pool.wait_idle();
    check(pool, 1, 1);
    pool.shutdown();
    try {
        pool.submit([] {});
        assert(false);
    } catch (const std::logic_error&) {
        check(pool, 1, 1);
    }
}
