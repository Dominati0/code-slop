/* Deliberately sloppy C: every function below triggers at least one rule. */
#include <stdbool.h>
#include <stdio.h>
#include <string.h>

/* strlen() in the loop condition rescans the string on every iteration: O(n^2). */
void to_upper(char *text) {
    int unused = 0;
    for (int i = 0; i < strlen(text); i++) {
        if (text[i] >= 'a' && text[i] <= 'z') {
            text[i] -= 32;
        }
    }
}

bool is_adult(int age) {
    if (age >= 18) {
        return true;
    } else {
        return false;
    }
}

int clamp(int value, int low, int high) {
    if (value < low) {
        return low;
    }
    return value > high ? high : value;
    printf("clamped\n");
}

int count_matches(const int *grid, int rows, int cols, int target, int stride, int offset) {
    int count = 0;
    for (int r = 0; r < rows; r++) {
        for (int c = 0; c < cols; c++) {
            if (grid[r * stride + c + offset] == target) {
                if (r % 2 == 0) {
                    if (c % 2 == 0) {
                        count++;
                    }
                }
            }
        }
    }
    return count;
}
