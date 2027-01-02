#pragma once

#include <cstddef>
#include <iosfwd>
#include <string>

namespace pixelforge {

struct JsonRequest {
    std::string input;
    std::string output;
    std::string filter;
    std::size_t threads;
    std::size_t tile_size;
};

struct JobStats {
    double processing_ms = 0;
    std::size_t tiles_total = 0;
    std::size_t tiles_completed = 0;
};

JsonRequest read_json_request(std::istream& input);
void write_json_result(std::ostream& output, const JobStats& stats,
                       const char* error_code = nullptr, const char* message = nullptr);
int run_json(std::istream& input, std::ostream& output, std::ostream& errors);

} // namespace pixelforge
