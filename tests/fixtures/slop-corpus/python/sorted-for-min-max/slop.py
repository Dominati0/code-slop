def spread(items):
    smallest = sorted(items)[0]
    largest = sorted(items)[-1]
    return largest - smallest


def latest(events):
    return sorted(events, key=lambda e: e["time"], reverse=True)[0]
