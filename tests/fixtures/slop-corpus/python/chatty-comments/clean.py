import csv
import sys
from pathlib import Path


def load_prices(path: Path) -> dict[str, float]:
    with path.open(newline="") as f:
        return {row["sku"]: float(row["price"]) for row in csv.DictReader(f)}


if __name__ == "__main__":
    print(load_prices(Path(sys.argv[1])))
