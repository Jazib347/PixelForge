#include "task_queue.hpp"
#include "thread_pool.hpp"

#include <cstdio>
#include <cstdlib>
#include <stdexcept>
#include <system_error>
#include <utility>

namespace pixelforge {
namespace {

void check_initialization(int result, const char* operation) {
    if (result != 0) {
        throw std::system_error(result, std::generic_category(), operation);
    }
}

void require_success(int result, const char* operation) noexcept {
    if (result != 0) {
        std::fprintf(stderr, "%s failed with Pthreads error %d\n", operation, result);
        std::abort();
    }
}

class QueueLock {
public:
    explicit QueueLock(pthread_mutex_t& mutex) noexcept : mutex_(mutex) {
        require_success(pthread_mutex_lock(&mutex_), "pthread_mutex_lock");
    }

    ~QueueLock() {
        require_success(pthread_mutex_unlock(&mutex_), "pthread_mutex_unlock");
    }

    QueueLock(const QueueLock&) = delete;
    QueueLock& operator=(const QueueLock&) = delete;

    void wait(pthread_cond_t& condition) noexcept {
        require_success(pthread_cond_wait(&condition, &mutex_), "pthread_cond_wait");
    }

private:
    pthread_mutex_t& mutex_;
};

}  // namespace

TaskQueue::TaskQueue() {
    check_initialization(pthread_mutex_init(&mutex_, nullptr), "pthread_mutex_init");
    try {
        check_initialization(pthread_cond_init(&work_available_, nullptr), "pthread_cond_init");
        try {
            check_initialization(pthread_cond_init(&idle_, nullptr), "pthread_cond_init");
        } catch (...) {
            require_success(pthread_cond_destroy(&work_available_), "pthread_cond_destroy");
            throw;
        }
    } catch (...) {
        require_success(pthread_mutex_destroy(&mutex_), "pthread_mutex_destroy");
        throw;
    }
}

TaskQueue::~TaskQueue() {
    require_success(pthread_cond_destroy(&idle_), "pthread_cond_destroy");
    require_success(pthread_cond_destroy(&work_available_), "pthread_cond_destroy");
    require_success(pthread_mutex_destroy(&mutex_), "pthread_mutex_destroy");
}

void TaskQueue::submit(Task task) {
    if (!task) {
        throw std::invalid_argument("cannot submit an empty task");
    }
    QueueLock lock(mutex_);
    if (closed_) {
        throw std::logic_error("task queue is closed");
    }
    tasks_.push(std::move(task));
    if (batch_finished_) {
        total_ = 0;
        completed_ = 0;
        batch_finished_ = false;
    }
    ++total_;
    require_success(pthread_cond_signal(&work_available_), "pthread_cond_signal");
}

bool TaskQueue::wait_pop(Task& task) {
    Task next;
    {
        QueueLock lock(mutex_);
        while (tasks_.empty() && !closed_) {
            lock.wait(work_available_);
        }
        if (tasks_.empty()) {
            return false;
        }
        next.swap(tasks_.front());
        tasks_.pop();
        ++active_;
    }
    task.swap(next);
    return true;
}

void TaskQueue::complete(std::exception_ptr failure) noexcept {
    QueueLock lock(mutex_);
    if (active_ == 0) {
        std::fprintf(stderr, "TaskQueue::complete called without a claimed task\n");
        std::abort();
    }
    if (!failure) {
        ++completed_;
    } else if (!failure_) {
        failure_ = std::move(failure);
    }
    --active_;
    if (tasks_.empty() && active_ == 0) {
        require_success(pthread_cond_broadcast(&idle_), "pthread_cond_broadcast");
    }
}

void TaskQueue::wait_idle() {
    std::exception_ptr failure;
    {
        QueueLock lock(mutex_);
        while (!tasks_.empty() || active_ != 0) {
            lock.wait(idle_);
        }
        batch_finished_ = true;
        failure.swap(failure_);
    }
    if (failure) {
        std::rethrow_exception(failure);
    }
}

TileMetrics TaskQueue::metrics() {
    QueueLock lock(mutex_);
    return {total_, completed_};
}

void TaskQueue::close() noexcept {
    QueueLock lock(mutex_);
    if (!closed_) {
        closed_ = true;
        require_success(pthread_cond_broadcast(&work_available_), "pthread_cond_broadcast");
    }
}

}  // namespace pixelforge
