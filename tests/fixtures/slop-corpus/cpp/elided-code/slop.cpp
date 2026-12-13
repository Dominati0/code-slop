#include <string>
#include <vector>

class Inventory {
public:
    void add(const std::string& name, int count) {
        names_.push_back(name);
        counts_.push_back(count);
    }

    int count(const std::string& name) const {
        // ... rest of the implementation ...
        return 0;
    }

    // ... other methods omitted for brevity

private:
    std::vector<std::string> names_;
    std::vector<int> counts_;
};
