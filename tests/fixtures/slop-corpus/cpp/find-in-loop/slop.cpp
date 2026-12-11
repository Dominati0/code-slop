#include <algorithm>
#include <vector>

std::vector<int> intersection(const std::vector<int>& a, const std::vector<int>& b) {
    std::vector<int> result;
    for (int x : a) {
        if (std::find(b.begin(), b.end(), x) != b.end()) {
            result.push_back(x);
        }
    }
    return result;
}
