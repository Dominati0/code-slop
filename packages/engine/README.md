# codeslop-engine

The shared Code Slop analysis engine. It parses Python, JavaScript,
TypeScript, C, C++, Java and Go source, runs the static rules, computes
metrics and produces a transparent quality score. It has no knowledge of the CLI, API or web app.

The core (Python analysis) has no runtime dependencies. JavaScript and
TypeScript need the optional Tree-sitter extra:

```bash
pip install "codeslop-engine[javascript]"
```

Without it, `SUPPORTED_LANGUAGES` is `("python",)` and analysing a `.js`/`.ts`
file raises `UnsupportedLanguageError` with that install hint.

The other languages use their own extras the same way:

```bash
pip install "codeslop-engine[cpp]"    # C and C++
pip install "codeslop-engine[java]"   # Java
pip install "codeslop-engine[go]"     # Go
```

```python
from codeslop_engine import analyze

report = analyze(open("main.py").read(), filename="main.py")
print(report.score.overall)
print(report.to_dict())  # the JSON shape shared by every interface
```

See the repository's `docs/` for the rule catalogue and the scoring methodology.
