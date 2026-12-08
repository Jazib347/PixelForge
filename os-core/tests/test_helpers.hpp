#pragma once

#include <stdexcept>
#include <string>
#include <string_view>

inline void require(bool condition, const char* description) {
    if (!condition) {
        throw std::runtime_error(description);
    }
}

template<class Error, class Operation>
void require_error(Operation operation, std::string_view expected) {
    try {
        operation();
    } catch (const Error& error) {
        if (std::string_view(error.what()).find(expected) == std::string_view::npos) {
            throw std::runtime_error("unexpected error: " + std::string(error.what()));
        }
        return;
    }
    throw std::runtime_error("expected error: " + std::string(expected));
}
