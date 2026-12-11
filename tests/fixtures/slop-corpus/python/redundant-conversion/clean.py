def summarize(values, label):
    count = len(values)
    return f"{label}: {count} values", sorted(values), count > 0
