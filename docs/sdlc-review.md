# MCP SDLC Change Review

The `review_sdlc_change` MCP tool is a developer-workflow accelerator for
bounded, inspectable change analysis. It is useful before code review or as a
deterministic CI quality gate; it is not an autonomous merge authority.

## Inputs and deterministic outputs

The tool accepts a unified diff, up to 20 relative-path context files, a list of
available tests, an objective, and a context character budget. It returns:

- changed paths and added/removed line counts;
- rule-based security, data-contract, dependency, delivery, and size risks;
- up to eight tests ranked by changed-path token overlap;
- a concise documentation draft;
- bounded repository snippets labeled with evidence IDs;
- a model status and evidence-cited findings when the optional adapter is used;
- guardrail events, a safe trace ID, and `human_review_required: true`.

## Context engineering contract

Changed files receive the highest context priority. Related tests and
documentation receive additional weight, then all snippets are clipped to the
configured budget. The packet separates the objective, change summary, risks,
tests, and untrusted repository context. This makes ranking, truncation, and
provenance visible to callers instead of hiding them inside a prompt.

## Optional model path

Set `SDLC_LLM_BASE_URL`, `SDLC_LLM_MODEL`, and `SDLC_LLM_API_KEY`, then call the
tool with `use_llm=true`. The adapter sends a temperature-zero request to an
OpenAI-compatible `/chat/completions` endpoint. Model issues are accepted only
when severity and text fields match the schema and every cited evidence ID
exists in the packet. Provider, parsing, or evidence failures return an empty
model issue set plus a guardrail event; deterministic analysis still succeeds.

## Evaluation and CI

Run the SDLC quality gate with:

```bash
mcp-agent-runtime sdlc-eval --cases evals/sdlc_review_cases.json --report-dir reports
```

GitHub Actions runs unit and MCP integration tests plus both runtime and SDLC
evaluation suites on Python 3.11, Python 3.12, and the restricted container
path. Hosted model calls are intentionally excluded from CI.
