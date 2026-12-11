#include <stdlib.h>
#include <string.h>

char *duplicate_string(const char *source) {
    size_t size = strlen(source) + 1;
    char *copy = malloc(size);
    if (copy != NULL) {
        memcpy(copy, source, size);
    }
    return copy;
}

int *make_range(size_t n) {
    int *values = malloc(n * sizeof *values);
    if (values == NULL) {
        return NULL;
    }
    for (size_t i = 0; i < n; i++) {
        values[i] = (int)i;
    }
    return values;
}
