#include <iostream>
#include <string>

class LoggerManager {
public:
    static LoggerManager& getInstance() {
        static LoggerManager instance;
        return instance;
    }

    void logMessage(const std::string& message) {
        // Log the message to the console
        std::cout << "[LOG] " << message << std::endl;
    }

private:
    LoggerManager() {}
    LoggerManager(const LoggerManager&) = delete;
    LoggerManager& operator=(const LoggerManager&) = delete;
};

void run() {
    LoggerManager::getInstance().logMessage("Application started successfully!");
}
