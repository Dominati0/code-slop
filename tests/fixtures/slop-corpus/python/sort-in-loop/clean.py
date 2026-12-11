def above_median(items):
    if not items:
        return []
    median = sorted(items)[len(items) // 2]
    return [item for item in items if item > median]
