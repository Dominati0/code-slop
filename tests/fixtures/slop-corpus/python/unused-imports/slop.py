import os
import sys
import json
import logging
from typing import Any, Dict, List, Optional, Union
from collections import defaultdict


def word_counts(text: str) -> Dict[str, int]:
    counts = defaultdict(int)
    for word in text.split():
        counts[word.lower()] += 1
    return dict(counts)
