#include <stdio.h>

enum { PAIRS = 4 };

struct operation {
    const char *name;
    double (*apply)(double, double);
};

static double add(double a, double b) { return a + b; }
static double subtract(double a, double b) { return a - b; }
static double multiply(double a, double b) { return a * b; }

static const struct operation OPERATIONS[] = {
    {"Addition", add},
    {"Subtraction", subtract},
    {"Multiplication", multiply},
};

int main(void) {
    const double numbers[PAIRS][2] = {{10, 20}, {30, 40}, {50, 60}, {70, 80}};

    for (int i = 0; i < PAIRS; i++) {
        printf("\nBatch %d\n", i + 1);
        for (size_t k = 0; k < sizeof OPERATIONS / sizeof OPERATIONS[0]; k++) {
            double result = OPERATIONS[k].apply(numbers[i][0], numbers[i][1]);
            printf("%s: %.2f\n", OPERATIONS[k].name, result);
        }
    }
    return 0;
}
