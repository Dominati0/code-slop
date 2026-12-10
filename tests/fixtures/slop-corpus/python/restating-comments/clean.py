def calculate_average(numbers):
    """Mean of `numbers`; 0 for an empty sequence (callers chart it as a flat line)."""
    if not numbers:
        return 0
    return sum(numbers) / len(numbers)
