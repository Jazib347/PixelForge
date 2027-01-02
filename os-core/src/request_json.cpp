#include "request_json.hpp"

#include <nlohmann/json.hpp>

#include <array>
#include <cstdint>
#include <istream>
#include <ostream>
#include <set>
#include <stdexcept>
#include <string_view>

namespace pixelforge {
namespace {

using Json = nlohmann::json;

std::string require_string(const Json& request, const char* field)
{
    const auto& value = request.at(field);
    if (value.is_string()) {
        auto text = value.get<std::string>();
        if (!text.empty() && text.find('\0') == std::string::npos) return text;
    }
    throw std::invalid_argument(std::string(field) + " must be a nonempty string without NUL");
}

std::size_t require_integer(const Json& request, const char* field, std::uint64_t maximum)
{
    const auto& value = request.at(field);
    if (value.is_number_unsigned()) {
        const auto number = value.get<std::uint64_t>();
        if (number >= 1 && number <= maximum) return static_cast<std::size_t>(number);
    }
    throw std::invalid_argument(std::string(field) + " must be an integer from 1 to " +
                                std::to_string(maximum));
}

} // namespace

JsonRequest read_json_request(std::istream& input)
{
    std::array<char, 16 * 1024 + 1> buffer{};
    input.read(buffer.data(), buffer.size());
    const auto size = input.gcount();
    if (!input.eof() || input.bad()) {
        throw std::invalid_argument("request must be readable and at most 16 KiB");
    }

    if (std::string_view(buffer.data(), static_cast<std::size_t>(size)).find('\0') !=
        std::string_view::npos) {
        throw std::invalid_argument("request contains a raw NUL");
    }

    std::set<std::string> keys;
    const auto inspect = [&](int depth, Json::parse_event_t event, Json& value) {
        // This protocol is a flat object. Reject nesting during parsing.
        if (event == Json::parse_event_t::array_start ||
            (depth > 0 && event == Json::parse_event_t::object_start)) {
            throw std::invalid_argument("request must be a flat JSON object");
        }
        if (event == Json::parse_event_t::key && !keys.insert(value.get<std::string>()).second) {
            throw std::invalid_argument("duplicate JSON field");
        }
        return true;
    };
    const auto request = Json::parse(buffer.data(), buffer.data() + size, inspect);
    if (!request.is_object() || request.size() != 5) {
        throw std::invalid_argument("expected input, output, filter, threads and tile_size");
    }
    return {require_string(request, "input"), require_string(request, "output"),
            require_string(request, "filter"), require_integer(request, "threads", 64),
            require_integer(request, "tile_size", 4096)};
}

void write_json_result(std::ostream& output, const JobStats& stats,
                       const char* error_code, const char* message)
{
    const Json error = error_code ? Json{{"code", error_code}, {"message", message}} : Json();
    const Json result{{"ok", error_code == nullptr}, {"processing_ms", stats.processing_ms},
                      {"tiles_total", stats.tiles_total}, {"tiles_completed", stats.tiles_completed},
                      {"error", error}};
    output << result.dump() << '\n';
}

} // namespace pixelforge
