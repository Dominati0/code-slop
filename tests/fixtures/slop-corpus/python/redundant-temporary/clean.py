def full_name(first, last):
    return f"{first} {last}".strip()


def is_adult(age):
    return age >= 18


def total_price(items):
    return sum(item["price"] * item["qty"] for item in items)
