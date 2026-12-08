#pragma once

#include <iosfwd>

namespace pixelforge {

int run_cli(int argc, const char* const argv[], std::ostream& output, std::ostream& errors);

} // namespace pixelforge
