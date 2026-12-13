#include <cstddef>
#include <string>
#include <vector>

class Inventory {
public:
    void add(const std::string& name, int count) {
        names_.push_back(name);
        counts_.push_back(count);
    }

    int count(const std::string& name) const {
        for (std::size_t i = 0; i < names_.size(); ++i) {
            if (names_[i] == name) {
                return counts_[i];
            }
        }
        return 0;
    }

private:
    std::vector<std::string> names_;
    std::vector<int> counts_;
};
