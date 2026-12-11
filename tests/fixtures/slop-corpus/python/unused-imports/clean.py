from collections import Counter


def word_counts(text: str) -> dict[str, int]:
    return dict(Counter(word.lower() for word in text.split()))
