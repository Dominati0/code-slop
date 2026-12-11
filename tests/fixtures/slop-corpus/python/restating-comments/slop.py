def calculate_average(numbers):
    """
    Calculate the average of a list of numbers.

    Args:
        numbers (list): A list of numbers.

    Returns:
        float: The average of the numbers.
    """
    # Initialize the total to zero
    total = 0
    # Initialize the count to zero
    count = 0
    # Loop through each number in the list
    for number in numbers:
        # Add the number to the total
        total += number
        # Increment the count
        count += 1
    # Check if the count is zero to avoid division by zero
    if count == 0:
        # Return zero if the list is empty
        return 0
    # Calculate the average
    average = total / count
    # Return the average
    return average
