#include <map>
#include <string>
#include <vector>

int total_length(const std::vector<std::string>& words) {
    int total = 0;
    for (const auto& word : words) {
        total += static_cast<int>(word.size());
    }
    return total;
}

bool has_key(const std::map<std::string, int>& table, const std::string& key) {
    return table.find(key) != table.end();
}
