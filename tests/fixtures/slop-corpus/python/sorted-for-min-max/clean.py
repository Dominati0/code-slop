def spread(items):
    return max(items) - min(items)


def latest(events):
    return max(events, key=lambda e: e["time"])
