# codeslop CLI

Not built yet: the CLI is Phase 3 of the roadmap. It will be a Typer + Rich
application that imports `codeslop_engine` directly:

```
codeslop analyze main.py
codeslop analyze main.py --format json
codeslop analyze main.py --explain
codeslop --version
```

Until then, the engine can be used from Python; see the root README.
