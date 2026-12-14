#include <stdio.h>
#include <string.h>

int main(void) {
    static char line[200000];
    if (!fgets(line, sizeof line, stdin)) return 1;
    int spaces = 0;
    for (int i = 0; i < strlen(line); i++) {
        if (line[i] == ' ') spaces++;
    }
    printf("%d\n", spaces);
    return 0;
}
