def frequencies(items):
    items = list(items)
    counts = {}
    for item in items:
        counts[item] = items.count(item)
    return counts
