# codeslop-engine

The shared Code Slop analysis engine. It parses Python source, runs the static
rules, computes metrics and produces a transparent quality score. It has no
runtime dependencies and no knowledge of the CLI, API or web app.

```python
from codeslop_engine import analyze

report = analyze(open("main.py").read(), filename="main.py")
print(report.score.overall)
print(report.to_dict())  # the JSON shape shared by every interface
```

See the repository's `docs/` for the rule catalogue and the scoring methodology.
