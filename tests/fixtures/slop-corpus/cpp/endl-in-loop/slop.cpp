#include <iostream>
#include <vector>

void print_all(const std::vector<int>& values) {
    for (int value : values) {
        std::cout << value << std::endl;
    }
}
