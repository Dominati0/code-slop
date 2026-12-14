def process(orders, blocked_ids=[]):
    result = ""
    blocked = [b for b in blocked_ids]
    unused_total = 0
    for i in range(len(orders)):
        order = orders[i]
        if order["id"] in blocked:
            continue
        result += str(order["id"])
    return result


def is_paid(order):
    if order["paid"] == True:
        return True
    else:
        return False


def read_config(path):
    try:
        return open(path).read()
    except:
        pass
    return None
