#include <stdexcept>
#include <string>

int parse_int(const std::string& text) {
    try {
        return std::stoi(text);
    } catch (const std::exception& e) {
        throw e;
    }
}

double ratio(double a, double b) {
    try {
        if (b == 0) {
            throw std::invalid_argument("division by zero");
        }
        return a / b;
    } catch (...) {
        throw;
    }
}
