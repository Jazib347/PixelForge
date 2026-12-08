#ifdef NDEBUG
#undef NDEBUG
#endif

#include "task_queue.hpp"

#include <cassert>
#include <chrono>
#include <future>
#include <stdexcept>

using pixelforge::TaskQueue;
using namespace std::chrono_literals;

int main() {
    TaskQueue queue;
    int next_id = 0;
    for (int id = 0; id < 512; ++id) {
        queue.submit([&, id] {
            assert(id == next_id);
            ++next_id;
        });
    }

    queue.close();
    TaskQueue::Task task;
    while (queue.wait_pop(task)) {
        task();
        queue.complete();
    }
    queue.wait_idle();
    assert(next_id == 512);
    try {
        queue.submit([] {});
        assert(false);
    } catch (const std::logic_error&) {
    }

    TaskQueue waiting_queue;
    std::promise<void> ready;
    auto consumer = std::async(std::launch::async, [&] {
        TaskQueue::Task awaited;
        ready.set_value();
        assert(waiting_queue.wait_pop(awaited));
        awaited();
        waiting_queue.complete();
        assert(!waiting_queue.wait_pop(awaited));
    });
    ready.get_future().wait();
    assert(consumer.wait_for(25ms) == std::future_status::timeout);

    std::promise<void> ran;
    auto ran_future = ran.get_future();
    waiting_queue.submit([&] { ran.set_value(); });
    ran_future.get();
    waiting_queue.close();
    consumer.get();
}
