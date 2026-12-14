import csv
from pathlib import Path


def load_prices(path: Path) -> dict[str, float]:
    # This is a simple implementation that reads prices from a CSV file.
    # Feel free to adjust the column names as needed.
    prices = {}
    with path.open(newline="") as f:
        for row in csv.DictReader(f):
            # You can customize this to fit your specific needs
            prices[row["sku"]] = float(row["price"])
    return prices


if __name__ == "__main__":
    # Example usage:
    # Make sure to replace the path below with your own file.
    print(load_prices(Path("prices.csv")))
