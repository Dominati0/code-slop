/* Returns 0 and stores the quotient, or -1 when the denominator is zero. */
int divide(double numerator, double denominator, double *quotient) {
    if (denominator == 0) {
        return -1;
    }
    *quotient = numerator / denominator;
    return 0;
}
