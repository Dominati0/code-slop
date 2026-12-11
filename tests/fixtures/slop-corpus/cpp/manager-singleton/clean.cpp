#include <iostream>
#include <string>

void log_message(const std::string& message) {
    std::clog << "[LOG] " << message << '\n';
}

void run() {
    log_message("application started");
}
