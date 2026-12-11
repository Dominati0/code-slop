#include <stdexcept>
#include <string>

int parse_int(const std::string& text) {
    return std::stoi(text);
}

double ratio(double a, double b) {
    if (b == 0) {
        throw std::invalid_argument("division by zero");
    }
    return a / b;
}
