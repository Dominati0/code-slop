#include <ctype.h>
#include <string.h>

int count_vowels(const char *text) {
    int count = 0;
    for (const char *p = text; *p != '\0'; p++) {
        if (strchr("aeiou", tolower((unsigned char)*p)) != NULL) {
            count++;
        }
    }
    return count;
}

void to_upper(char *text) {
    for (; *text != '\0'; text++) {
        *text = (char)toupper((unsigned char)*text);
    }
}
