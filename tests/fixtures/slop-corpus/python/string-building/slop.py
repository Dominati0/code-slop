def to_csv_line(items):
    line = ""
    for item in items:
        line += str(item) + ","
    return line[:-1]
