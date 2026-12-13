# Benchmarks

Scripts that measure Code Slop itself. (Benchmarking *your* code is `codeslop bench`; see the main README.)

* `slop_corpus.py`: scores every slop/clean pair in the [slop corpus](../tests/fixtures/slop-corpus/README.md)
  and regenerates the corpus README (`--readme`).
* `real_world.py`: runs the engine over directories of real code and counts, per rule and AI-style signal, how
  many files it fires in; `--only CS044,AIS014 -n 20` also lists hits to read. A rule meant to catch slop should
  be rare in well-maintained projects and every hit should be worth reading. Tests, examples and vendored code
  are skipped unless `--include-tests` is given.

```bash
git clone --depth 1 https://github.com/pallets/flask /tmp/rw/flask
uv run python benchmarks/real_world.py /tmp/rw/flask --only CS044,CS045,CS046 -n 20
```
