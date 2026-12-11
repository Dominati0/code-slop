def summarize(values, label):
    count = int(len(values))
    ordered = list(sorted(values))
    title = str(f"{label}: {count} values")
    has_values = bool(count > 0)
    return title, ordered, has_values
