#include <unordered_set>
#include <vector>

std::vector<int> intersection(const std::vector<int>& a, const std::vector<int>& b) {
    const std::unordered_set<int> in_b(b.begin(), b.end());
    std::vector<int> result;
    for (int x : a) {
        if (in_b.count(x) != 0) {
            result.push_back(x);
        }
    }
    return result;
}
