// Small, idiomatic C++ that should produce no findings.
#include <numeric>
#include <string>
#include <unordered_set>
#include <vector>

std::vector<int> common(const std::vector<int>& a, const std::vector<int>& b) {
    const std::unordered_set<int> lookup(b.begin(), b.end());
    std::vector<int> out;
    for (int x : a) {
        if (lookup.count(x) > 0) {
            out.push_back(x);
        }
    }
    return out;
}

long total(const std::vector<int>& prices) {
    return std::accumulate(prices.begin(), prices.end(), 0L);
}

bool is_valid(const std::string& name) {
    return !name.empty();
}
