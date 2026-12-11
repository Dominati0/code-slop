#include <map>
#include <string>
#include <vector>

int total_length(std::vector<std::string> words) {
    int total = 0;
    for (auto word : words) {
        total += static_cast<int>(word.size());
    }
    return total;
}

bool has_key(std::map<std::string, int> table, std::string key) {
    return table.find(key) != table.end();
}
