#include <stdlib.h>

struct buffer {
    char *data;
    int *offsets;
};

void buffer_destroy(struct buffer *buf) {
    if (buf->data != NULL) {
        free(buf->data);
    }
    if (buf->offsets) {
        free(buf->offsets);
        buf->offsets = NULL;
    }
    if (buf != NULL) {
        free(buf);
    }
}
