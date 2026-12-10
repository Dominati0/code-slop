def above_median(items):
    result = []
    for item in items:
        ordered = sorted(items)
        median = ordered[len(ordered) // 2]
        if item > median:
            result.append(item)
    return result
