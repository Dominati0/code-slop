#include <stdlib.h>

struct buffer {
    char *data;
    int *offsets;
};

void buffer_destroy(struct buffer *buf) {
    if (buf == NULL) {
        return;
    }
    free(buf->data);
    free(buf->offsets);
    free(buf);
}
