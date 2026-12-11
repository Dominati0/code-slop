def full_name(first, last):
    result = f"{first} {last}".strip()
    return result


def is_adult(age):
    is_adult_value = age >= 18
    return is_adult_value


def total_price(items):
    total = sum(item["price"] * item["qty"] for item in items)
    return total
