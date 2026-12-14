def process(orders, blocked_ids=()):
    blocked = set(blocked_ids)
    return "".join(
        str(order["id"])
        for order in orders
        if order["id"] not in blocked
    )


def is_paid(order):
    return order["paid"] is True


def read_config(path):
    try:
        with open(path) as handle:
            return handle.read()
    except OSError:
        return None
