# budget-agent

[![tests](https://github.com/engdesoftwareg/budget-agent/actions/workflows/tests.yml/badge.svg)](https://github.com/engdesoftwareg/budget-agent/actions/workflows/tests.yml)
[![python](https://img.shields.io/badge/python-3.9%20%7C%203.11%20%7C%203.12-blue)](https://github.com/engdesoftwareg/budget-agent/actions/workflows/tests.yml)
[![license](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**[▶ Live demo](https://engdesoftwareg.github.io/budget-agent/)** · [Versão em português](README.pt-BR.md)

An LLM agent with tool calling and a **mandatory spending cap**. No dependencies — Python standard library only.

```bash
python3 -m budget_agent "Summarize the headlines at https://example.com" --max-usd 0.05
```

## Problem

A tool-calling agent runs in a loop: model → tool → model → tool. Every round resends the entire conversation, so cost grows **quadratically**, not linearly.

An infinite loop in an agent doesn't freeze your machine — it quietly drains your API credit, and you find out when the invoice arrives. Most agent examples count tokens *after* the call, which is a report of the damage, not a control.

## Solution

The budget is checked **before** each call goes out, never after:

```python
from budget_agent import Agent, Budget, ChatClient

budget = Budget(modelo="MiniMax-M3", max_usd=0.05, max_calls=6)
agent = Agent(client=ChatClient("MiniMax-M3"), budget=budget, ferramentas={"read_url": read_url})

result = agent.run("What is the top headline on example.com?")
print(result["reply"], budget.report())
# chamadas: 3 | tokens: 4210 entrada + 380 saída = 4590 | custo: US$ 0.0017 | restante: US$ 0.0483
```

Design decisions worth defending in an interview:

- **Pessimistic estimate before, real numbers after.** `check()` projects the worst case (current conversation + `max_output_tokens`) and refuses if it would exceed the cap; `record()` then corrects it with the `usage` the API actually reported. Overestimating before you spend is cheap; underestimating is what costs money.
- **`Decimal`, never `float`.** Floating point accumulates error on every addition. Money is `Decimal` end to end.
- **An unpriced model is an error, not a guess.** `price_for()` raises `ModeloDesconhecido` instead of assuming zero — failing loudly beats billing blindly.
- **Price table outside the code** (`pricing.json`): prices change often and shouldn't require a deploy.
- **URLs come from the model, so they are untrusted input.** `safe_url()` blocks `localhost`, private ranges (10.x, 192.168.x, 172.16–31.x) and above all `169.254.169.254` — the AWS/GCP metadata endpoint, the usual path for cloud credential leaks. Schemes like `file://` are rejected too.
- **A failing tool becomes a message, not a crash.** The error goes back to the model as the tool result, and it continues with what it has.
- **Three independent caps:** `max_usd`, `max_tokens` and `max_calls`. At least one is required — there is no "unlimited by accident" agent.

> ⚠️ The values in `pricing.json` are a starting point. **Check the current prices on your provider's page** and adjust them before trusting the numbers — the table is yours to maintain.

## Running it

```bash
git clone https://github.com/engdesoftwareg/budget-agent.git
cd budget-agent

cp .env.example .env       # put your LLM_API_KEY here
export LLM_API_KEY="your-key"

python3 -m budget_agent "your question" --max-usd 0.05
```

Options: `--modelo` · `--max-usd` · `--max-tokens` · `--max-calls` · `--url` (any OpenAI-compatible `/v1/chat/completions` endpoint: MiniMax, OpenAI, Groq…).

The key comes from the environment or `.env`, never from the code. When the API returns an error, only the HTTP status is shown — the response body can echo authentication headers.

## Tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

**44 tests, ~0.1 s, zero network calls.** The agent loop is tested against a fake client that returns canned responses, so tool behaviour, failures and budget overruns can all be verified without spending a cent or needing an API key.

They cover: `Decimal` cost arithmetic, token estimation, all three cap types (including the guarantee that **nothing is billed when the check refuses**), tool execution and failure, the round limit, 10 malicious URLs that `safe_url()` must block, and a check that the live demo page never drifts from `pricing.json`.

These tests already paid for themselves: they caught a real bug where `file:///etc/passwd` slipped past the filter, because the code blindly prefixed `https://` to anything with an unrecognized scheme.

CI runs on **Python 3.9, 3.11 and 3.12** for every push and pull request.

## Result

The agent completes the full cycle — question, page read, answer — **without ever crossing the configured cap**, and reports what it cost in both tokens and dollars.

In practice: an infinite tool loop stops at the configured round and raises `BudgetExceeded`, instead of burning credit until somebody notices.

## License

MIT
