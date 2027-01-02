CXX ?= g++
CPPFLAGS += -Iinclude
CXXFLAGS ?= -O2 -g
CORE_FLAGS := -std=c++17 -Wall -Wextra -Wpedantic
BUILD_DIR ?= build
TEAM_SOURCES ?= src/image.cpp src/tile.cpp src/thread_pool.cpp $(wildcard src/task_queue.cpp) src/blur.cpp src/sharpen.cpp src/edge_detection.cpp
HEADERS := $(wildcard include/*.hpp)
MISSING_SOURCES := $(filter-out $(wildcard $(TEAM_SOURCES)),$(TEAM_SOURCES))
CORE := src/main.cpp src/request_json.cpp src/grayscale.cpp src/output.cpp

.PHONY: all test test-integration test-asan clean check-team test-json-fixture
all: pixelforge

check-team:
	@test -n "$(TEAM_SOURCES)" || { printf '%s\n' "Set TEAM_SOURCES to the teammate modules."; exit 1; }
	@test -z "$(MISSING_SOURCES)" || { printf '%s\n' "Missing production modules: $(MISSING_SOURCES)"; exit 1; }

pixelforge: check-team $(CORE) $(HEADERS) $(wildcard $(TEAM_SOURCES))
	$(CXX) $(CPPFLAGS) $(CORE_FLAGS) $(CXXFLAGS) -pthread $(CORE) $(TEAM_SOURCES) $(LDFLAGS) $(LDLIBS) -o $@

$(BUILD_DIR):
	mkdir -p "$@"

$(BUILD_DIR)/test-grayscale: src/grayscale.cpp tests/test_grayscale.cpp $(HEADERS) | $(BUILD_DIR)
	$(CXX) $(CPPFLAGS) $(CORE_FLAGS) $(CXXFLAGS) $(filter %.cpp,$^) $(LDFLAGS) $(LDLIBS) -o $@

$(BUILD_DIR)/test-sharpen: src/sharpen.cpp tests/test_sharpen.cpp $(HEADERS) | $(BUILD_DIR)
	$(CXX) $(CPPFLAGS) $(CORE_FLAGS) $(CXXFLAGS) $(filter %.cpp,$^) $(LDFLAGS) $(LDLIBS) -o $@

$(BUILD_DIR)/test-edge-detection: src/edge_detection.cpp src/grayscale.cpp tests/test_edge_detection.cpp $(HEADERS) | $(BUILD_DIR)
	$(CXX) $(CPPFLAGS) $(CORE_FLAGS) $(CXXFLAGS) $(filter %.cpp,$^) $(LDFLAGS) $(LDLIBS) -o $@

$(BUILD_DIR)/test-output: src/output.cpp tests/test_output.cpp $(HEADERS) | $(BUILD_DIR)
	$(CXX) $(CPPFLAGS) $(CORE_FLAGS) $(CXXFLAGS) $(filter %.cpp,$^) $(LDFLAGS) $(LDLIBS) -o $@

$(BUILD_DIR)/test-cli-isolated: $(CORE) tests/test_cli.cpp tests/cli_doubles.cpp $(HEADERS) | $(BUILD_DIR)
	$(CXX) $(CPPFLAGS) $(CORE_FLAGS) $(CXXFLAGS) -DPIXELFORGE_TEST_CLI -DPIXELFORGE_ISOLATED_TEST $(filter %.cpp,$^) $(LDFLAGS) $(LDLIBS) -o $@

$(BUILD_DIR)/test-cli-integration: check-team $(CORE) tests/test_cli.cpp $(HEADERS) $(wildcard $(TEAM_SOURCES)) | $(BUILD_DIR)
	$(CXX) $(CPPFLAGS) $(CORE_FLAGS) $(CXXFLAGS) -pthread -DPIXELFORGE_TEST_CLI $(CORE) tests/test_cli.cpp $(TEAM_SOURCES) $(LDFLAGS) $(LDLIBS) -o $@

$(BUILD_DIR)/test-pool-contract: check-team src/grayscale.cpp tests/test_pool_contract.cpp $(HEADERS) $(wildcard $(TEAM_SOURCES)) | $(BUILD_DIR)
	$(CXX) $(CPPFLAGS) $(CORE_FLAGS) $(CXXFLAGS) -pthread src/grayscale.cpp tests/test_pool_contract.cpp $(TEAM_SOURCES) $(LDFLAGS) $(LDLIBS) -o $@

$(BUILD_DIR)/test-filter-parallel: check-team src/sharpen.cpp src/edge_detection.cpp src/grayscale.cpp tests/test_filter_parallel.cpp $(HEADERS) $(wildcard $(TEAM_SOURCES)) | $(BUILD_DIR)
	$(CXX) $(CPPFLAGS) $(CORE_FLAGS) $(CXXFLAGS) -pthread src/sharpen.cpp src/edge_detection.cpp src/grayscale.cpp tests/test_filter_parallel.cpp $(filter src/tile.cpp src/thread_pool.cpp src/task_queue.cpp,$(TEAM_SOURCES)) $(LDFLAGS) $(LDLIBS) -o $@

$(BUILD_DIR)/pixelforge-json-fixture: $(CORE) tests/cli_doubles.cpp $(HEADERS) | $(BUILD_DIR)
	$(CXX) $(CPPFLAGS) $(CORE_FLAGS) $(CXXFLAGS) $(filter %.cpp,$^) $(LDFLAGS) $(LDLIBS) -o $@

test-json-fixture: $(BUILD_DIR)/pixelforge-json-fixture
	python3 tests/test_json_mode.py --fixture $(BUILD_DIR)/pixelforge-json-fixture

$(BUILD_DIR)/test-pool-metrics: src/task_queue.cpp src/thread_pool.cpp tests/test_pool_metrics.cpp $(HEADERS) | $(BUILD_DIR)
	$(CXX) $(CPPFLAGS) $(CORE_FLAGS) $(CXXFLAGS) -pthread $(filter %.cpp,$^) $(LDFLAGS) $(LDLIBS) -o $@

test: $(BUILD_DIR)/test-pool-metrics $(BUILD_DIR)/test-grayscale $(BUILD_DIR)/test-sharpen $(BUILD_DIR)/test-edge-detection $(BUILD_DIR)/test-output $(BUILD_DIR)/test-cli-isolated test-json-fixture
	timeout 30s $(BUILD_DIR)/test-pool-metrics
	$(BUILD_DIR)/test-grayscale
	$(BUILD_DIR)/test-sharpen
	$(BUILD_DIR)/test-edge-detection
	$(BUILD_DIR)/test-output
	$(BUILD_DIR)/test-cli-isolated

test-integration: pixelforge $(BUILD_DIR)/test-cli-integration $(BUILD_DIR)/test-pool-contract $(BUILD_DIR)/test-filter-parallel
	./pixelforge --help
	$(BUILD_DIR)/test-cli-integration
	$(BUILD_DIR)/test-pool-contract
	$(BUILD_DIR)/test-filter-parallel
	python3 tests/test_json_mode.py ./pixelforge

test-asan:
	ASAN_OPTIONS=detect_leaks=1 $(MAKE) test BUILD_DIR="$(BUILD_DIR)/asan" CXXFLAGS="-O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -fno-pie" LDFLAGS="-fsanitize=address,undefined -no-pie"

clean:
	$(RM) -r "$(BUILD_DIR)"
	$(RM) pixelforge
