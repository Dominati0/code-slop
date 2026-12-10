# AI features

AI is optional. Static analysis, the CLI, the report and the Optimization Lab's
comparison all work without it. When the server operator configures a
provider, two features appear in the web app:

* **Explain** (report page): an explanation of each engine finding, possible
  over-engineering the rules missed, algorithmic trade-offs, and an AI-style
  pattern assessment.
* **Propose** (Optimization Lab): a rewrite of the file, which the engine then
  compares with the original.

## Providers

| `CODESLOP_AI_PROVIDER` | What it uses | Model |
|---|---|---|
| `none` (default) | AI off | – |
| `anthropic` | Claude, through the official `anthropic` SDK with structured outputs | `CODESLOP_AI_MODEL`, default `claude-opus-5-5` |
| `openai` | Any OpenAI-compatible chat completions API with strict JSON schema output: OpenAI, Ollama, LM Studio, vLLM | `CODESLOP_AI_MODEL` (required) |

Other variables: `CODESLOP_AI_BASE_URL` (OpenAI-compatible servers),
`CODESLOP_AI_API_KEY` (optional; otherwise each SDK reads its own variables),
`CODESLOP_AI_EFFORT` (Anthropic effort level, default `medium`),
`CODESLOP_AI_TIMEOUT` (seconds, default 120),
`CODESLOP_AI_RATE_LIMIT_PER_MINUTE` (per client, default 10).

Credentials for Claude, on the machine that runs the API:

```bash
ant auth login        # or set ANTHROPIC_API_KEY
CODESLOP_AI_PROVIDER=anthropic uv run uvicorn codeslop_api.main:app
```

A local model, with nothing leaving your machine:

```bash
CODESLOP_AI_PROVIDER=openai CODESLOP_AI_MODEL=llama3.1 \
CODESLOP_AI_BASE_URL=http://localhost:11434/v1 uv run uvicorn codeslop_api.main:app
```

Claude requests enable the API's server-side fallback
(`fallbacks: "default"`): if the primary model declines a request, the API
retries it on a fallback model within the same call. A request that is still
declined returns a clear error, never a partial answer.

## Grounding and validation

The model receives the numbered source and the engine's report (findings with
ids, per-function metrics and complexity estimates) and is instructed to stay
within that evidence: no invented compiler errors, benchmarks or complexity
claims, and no score. Its answer must match a strict JSON schema and is then
checked by `codeslop_ai.service`:

* references to findings, lines or functions that do not exist are dropped and
  counted (`dropped_items`);
* any Big-O notation the engine did not report is listed as an unverified claim
  and marked in the UI;
* improved snippets are parsed and flagged when they do not parse;
* a proposed rewrite goes through `codeslop_engine.compare`: it must parse, its
  public interface (top-level functions and classes, public methods and their
  signatures) is compared, and it is re-analysed for the score, finding and
  complexity changes. `behavior_verified` is always `false`; static checks
  cannot prove equivalence.

AI output never changes the quality score.

## AI-style pattern assessment

The engine computes deterministic AI-style signals for every report, with no AI involved
([ai-style.md](ai-style.md)); they are passed to the model as evidence. The model lists observable stylistic signals sometimes associated with
generated code (comments that restate code, needless defensive checks, generic
names, single-use abstractions) and picks one of `insufficient_evidence`,
`few_signals`, `some_signals`, `many_signals`. Every response carries a fixed
disclaimer: it is not a determination of authorship, and it is separate from
code quality.

## Privacy

Using an AI feature sends the code and its report to the provider shown in
`GET /api/v1/health` (`ai.destination`). The web app shows this destination and
requires the user to agree before the first request in a session; the API
rejects requests without `third_party_consent: true`. Keys live only in the
API's environment and are never sent to the browser.
