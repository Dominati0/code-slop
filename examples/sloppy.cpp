// Deliberately sloppy C++: each function below triggers a rule or shows a quadratic Big-O estimate.
#include <algorithm>
#include <stdexcept>
#include <string>
#include <vector>

// std::find scans the vector on every iteration: O(n * m).
std::vector<int> common(const std::vector<int>& a, const std::vector<int>& b) {
    std::vector<int> out;
    for (int x : a) {
        if (std::find(b.begin(), b.end(), x) != b.end()) {
            out.push_back(x);
        }
    }
    return out;
}

long total(const std::vector<int>& prices) {
    long sum = 0;
    for (size_t i = 0; i < prices.size(); ++i) {
        sum += prices[i];
    }
    return sum;
}

bool has_duplicates(const std::vector<int>& items) {
    for (size_t i = 0; i < items.size(); ++i) {
        for (size_t j = i + 1; j < items.size(); ++j) {
            if (items[i] == items[j]) {
                return true;
            }
        }
    }
    return false;
}

bool is_valid(const std::string& name) {
    return name.empty() ? false : true;
}

int parse_port(const std::string& text) {
    int attempts = 0;
    try {
        return std::stoi(text);
    } catch (...) {
        return -1;
    }
}

void save(const std::string& path) {
    try {
        if (path.empty()) {
            throw std::invalid_argument("empty path");
        }
    } catch (const std::exception& error) {
    }
}
