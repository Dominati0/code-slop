# codeslop-ai

Provider-independent AI reasoning for Code Slop. The model receives the engine's
structured findings and metrics as context. Its output is validated before it is
shown: references to unknown findings, functions or lines are dropped,
complexity claims the engine did not make are flagged, and proposed code is
re-analysed by the engine. Static analysis never depends on this package.

Backends: Anthropic Claude (`pip install "codeslop-ai[anthropic]"`) and any
OpenAI-compatible API, including OpenAI, Ollama and LM Studio
(`pip install "codeslop-ai[openai]"`). Configuration: see `docs/ai.md`.
