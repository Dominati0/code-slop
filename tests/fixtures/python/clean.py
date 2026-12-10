"""A small, tidy module: the engine should find nothing to complain about."""


def mean(values: list[float]) -> float:
    if not values:
        raise ValueError("mean() of an empty list")
    return sum(values) / len(values)


def unique_words(text: str) -> set[str]:
    return {word.lower() for word in text.split()}


def count_matches(items: list[str], wanted: set[str]) -> int:
    return sum(1 for item in items if item in wanted)
