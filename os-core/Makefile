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

test: $(BUILD_DIR)/test-grayscale
	$(BUILD_DIR)/test-grayscale

test-asan:
	ASAN_OPTIONS=detect_leaks=1 $(MAKE) test BUILD_DIR="$(BUILD_DIR)/asan" CXXFLAGS="-O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -fno-pie" LDFLAGS="-fsanitize=address,undefined -no-pie"
