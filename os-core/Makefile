CXX ?= g++
CPPFLAGS += -Iinclude
CXXFLAGS ?= -O2 -g
CORE_FLAGS := -std=c++17 -Wall -Wextra -Wpedantic
BUILD_DIR ?= build
HEADERS := $(wildcard include/*.hpp)

.PHONY: all test test-asan
all: test

$(BUILD_DIR):
	mkdir -p "$@"

$(BUILD_DIR)/test-grayscale: src/grayscale.cpp tests/test_grayscale.cpp $(HEADERS) | $(BUILD_DIR)
	$(CXX) $(CPPFLAGS) $(CORE_FLAGS) $(CXXFLAGS) $(filter %.cpp,$^) $(LDFLAGS) $(LDLIBS) -o $@

$(BUILD_DIR)/test-pool-metrics: src/task_queue.cpp src/thread_pool.cpp tests/test_pool_metrics.cpp $(HEADERS) | $(BUILD_DIR)
	$(CXX) $(CPPFLAGS) $(CORE_FLAGS) $(CXXFLAGS) -pthread $(filter %.cpp,$^) $(LDFLAGS) $(LDLIBS) -o $@

test: $(BUILD_DIR)/test-grayscale $(BUILD_DIR)/test-pool-metrics
	$(BUILD_DIR)/test-grayscale
	timeout 30s $(BUILD_DIR)/test-pool-metrics

test-asan:
	ASAN_OPTIONS=detect_leaks=1 $(MAKE) test BUILD_DIR="$(BUILD_DIR)/asan" CXXFLAGS="-O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -fno-pie" LDFLAGS="-fsanitize=address,undefined -no-pie"
