typedef struct {
    double value;
    int success;
    int error_code;
} OperationResult;

OperationResult safe_divide(double numerator, double denominator) {
    OperationResult result;
    result.value = 0;
    result.success = 0;
    result.error_code = 0;

    if (denominator == 0) {
        result.success = 0;
        result.error_code = 1;
        return result;
    } else {
        result.value = numerator / denominator;
        result.success = 1;
        result.error_code = 0;
        return result;
    }
}
