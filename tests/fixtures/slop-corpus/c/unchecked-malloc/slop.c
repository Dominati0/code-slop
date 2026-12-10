#include <stdlib.h>
#include <string.h>

char *duplicate_string(const char *source) {
    char *copy = (char *)malloc((strlen(source) + 1) * sizeof(char));
    strcpy(copy, source);
    return copy;
}

int *make_range(int n) {
    int *values = malloc(n * sizeof(int));
    for (int i = 0; i < n; i++) {
        values[i] = i;
    }
    return values;
}
