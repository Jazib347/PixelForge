#include "filters.hpp"

#include <iostream>
#include <stdexcept>

using pixelforge::Image;
using pixelforge::grayscale;

int main()
{
    try {
        const Image source{5, 3, {
            0, 0, 0, 255, 255, 255, 255, 0, 0, 0, 255, 0, 0, 0, 255,
            20, 40, 60, 0, 0, 0, 20, 40, 60, 255, 255, 255, 255, 0, 0,
            255, 0, 0, 0, 255, 0, 255, 255, 255, 20, 40, 60, 0, 0, 255}};
        const auto original = source.pixels;
        Image destination{5, 3, std::vector<std::uint8_t>(45, 0xAA)};

        grayscale(source, destination, {0, 0, 5, 1});
        grayscale(source, destination, {4, 2, 5, 3});
        const std::uint8_t first_row[] = {0, 255, 77, 149, 29};
        for (std::size_t pixel = 0; pixel < 15; ++pixel) {
            unsigned expected = 0xAA;
            if (pixel < 5) expected = first_row[pixel];
            if (pixel == 14) expected = 29;
            for (std::size_t channel = 0; channel < 3; ++channel) {
                if (destination.pixels[3 * pixel + channel] != expected) {
                    throw std::runtime_error("unexpected grayscale channel at pixel " +
                                             std::to_string(pixel));
                }
            }
        }
        if (source.pixels != original) {
            throw std::runtime_error("grayscale changed the source");
        }
        std::cout << "Grayscale values, source immutability, and partial tile passed\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
