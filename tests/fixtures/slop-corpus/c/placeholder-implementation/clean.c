#include <stdio.h>

int read_sensor_value(FILE *device, int *value) {
    return fscanf(device, "%d", value) == 1 ? 0 : -1;
}

int save_reading(FILE *log, int sensor_id, int value) {
    return fprintf(log, "%d %d\n", sensor_id, value) < 0 ? -1 : 0;
}
