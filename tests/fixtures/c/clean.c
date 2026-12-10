/* Small, idiomatic C that should produce no findings. */
#include <ctype.h>
#include <stdbool.h>
#include <stddef.h>

void to_upper(char *text) {
    for (char *p = text; *p != '\0'; p++) {
        *p = (char)toupper((unsigned char)*p);
    }
}

bool is_adult(int age) {
    return age >= 18;
}

long total(const int *prices, size_t count) {
    long sum = 0;
    for (size_t i = 0; i < count; i++) {
        sum += prices[i];
    }
    return sum;
}
