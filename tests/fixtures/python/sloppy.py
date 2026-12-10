class OrderProcessor:
    def __init__(self, orders):
        self.orders = orders

    def process(self, blocked_ids=[]):
        result = ""
        blocked = [b for b in blocked_ids]
        unused_total = 0
        for i in range(len(self.orders)):
            order = self.orders[i]
            if order["id"] in blocked:
                continue
            limit = max(blocked_ids)
            result += str(order["id"])
        return result


def is_valid(flag):
    if flag == True:
        return True
    else:
        return False


def get_total(a, b):
    return add(a, b)


def add(a, b):
    return a + b


def risky(path):
    try:
        return open(path).read()
    except:
        pass
    return None
    print("done")


def deep(rows):
    for row in rows:
        if row:
            for cell in row:
                if cell:
                    if cell > 1:
                        if cell > 2:
                            return cell
    return 0


def area(width, height, depth):
    base = width * height + depth
    other = width * height + depth
    return base + other
