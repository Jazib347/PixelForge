#include "output.hpp"

#include <cerrno>
#include <cstdlib>
#include <cstdio>
#include <filesystem>
#include <stdexcept>
#include <system_error>
#include <unistd.h>
#include <vector>

namespace pixelforge {
namespace {

class TemporaryOutput {
public:
    explicit TemporaryOutput(const std::string& destination)
    {
        auto parent = std::filesystem::path(destination).parent_path();
        if (parent.empty()) parent = ".";
        auto pattern = (parent / ".pixelforge-output-XXXXXX").string();
        std::vector<char> writable(pattern.begin(), pattern.end());
        writable.push_back('\0');
        const int descriptor = ::mkstemp(writable.data());
        if (descriptor == -1) {
            throw std::system_error(errno, std::generic_category(), "create temporary output");
        }
        path_ = writable.data();
        if (::close(descriptor) != 0) {
            const int error = errno;
            ::unlink(path_.c_str());
            throw std::system_error(error, std::generic_category(), "close temporary output");
        }
    }

    ~TemporaryOutput()
    {
        if (!published_) ::unlink(path_.c_str());
    }

    const std::string& path() const noexcept { return path_; }
    void mark_published() noexcept { published_ = true; }

private:
    std::string path_;
    bool published_ = false;
};

void require_written_regular_file(const std::string& path)
{
    std::error_code error;
    const auto status = std::filesystem::symlink_status(path, error);
    if (error) {
        throw std::system_error(error, "inspect temporary output");
    }
    const auto size = std::filesystem::file_size(path, error);
    if (error) {
        throw std::system_error(error, "inspect temporary output size");
    }
    if (!std::filesystem::is_regular_file(status) || size == 0) {
        throw std::runtime_error("image writer did not produce a nonempty regular file");
    }
}

} // namespace

void publish_image(const std::string& destination, const Image& image,
                   ImageWriter writer, RenameFile rename_file)
{
    if (!writer) throw std::invalid_argument("image writer is required");
    TemporaryOutput temporary(destination);
    writer(temporary.path(), image);
    require_written_regular_file(temporary.path());

    const auto rename = rename_file ? rename_file : static_cast<RenameFile>(::rename);
    if (rename(temporary.path().c_str(), destination.c_str()) != 0) {
        throw std::system_error(errno, std::generic_category(), "publish image output");
    }
    temporary.mark_published();
}

} // namespace pixelforge
