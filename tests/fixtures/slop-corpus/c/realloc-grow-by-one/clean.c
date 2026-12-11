#include <stdlib.h>

int *read_positive(const int *input, size_t n, size_t *out_count) {
    int *result = malloc((n > 0 ? n : 1) * sizeof *result);
    if (result == NULL) {
        return NULL;
    }
    size_t count = 0;
    for (size_t i = 0; i < n; i++) {
        if (input[i] > 0) {
            result[count++] = input[i];
        }
    }
    *out_count = count;
    return result;
}
