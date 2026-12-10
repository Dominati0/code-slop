#include <ctype.h>
#include <string.h>

int count_vowels(const char *text) {
    int count = 0;
    for (size_t i = 0; i < strlen(text); i++) {
        char c = (char)tolower((unsigned char)text[i]);
        if (c == 'a' || c == 'e' || c == 'i' || c == 'o' || c == 'u') {
            count++;
        }
    }
    return count;
}

void to_upper(char *text) {
    for (int i = 0; i < (int)strlen(text); i++) {
        text[i] = (char)toupper((unsigned char)text[i]);
    }
}
