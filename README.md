# AutoFix - an autonomous bug-fixing AI agent

Give AutoFix a goal in plain English ("Fix buggy_average.py so its checks pass"). It **plans**,
then **reads, runs and edits** Python files using tools, **diagnoses its own failures**,
and writes a structured report. The LLM decides every action; nothing is hard-coded.

Built for the *Agentic AI Engineer Intern* take-home. No dataset is used: the agent reads files
at run time and the buggy programs in `samples/` are synthetic inputs I wrote.

## Setup (about 5 minutes)

You need Python 3.10+ (check with `python --version`).

```bash
# 1. get the code, open a terminal in this folder
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 2. add your API key
cp .env.example .env               # Windows: copy .env.example .env
# open .env and paste your key after LLM_API_KEY=
```

**Getting a free key (Groq):** create an account at https://console.groq.com, open *API Keys*,
create a key and paste it into `.env`. Other providers (Gemini, OpenAI, OpenRouter...) work too:
change `LLM_BASE_URL` and `LLM_MODEL` in `.env`. If you see a "model not found" error, pick a
current model name from your provider's model list.

## Run it

```bash
python -m autofix "Fix buggy_average.py so that all of its checks pass."
python -m autofix "buggy_wordcount.py crashes and returns wrong results. Make it work."

# demonstrate failure recovery: the first run_python call is made to "time out"
python -m autofix "Fix buggy_inventory.py so its checks pass." --inject-failure run_python:1

python run_samples.py              # runs all three scenarios in a row
```

Each run creates `runs/<timestamp>/` containing `transcript.txt` (plan, tool calls, results),
`report.md`, `report.json` and `workspace/` (the fixed copy). Your original `samples/` files are never changed.

## Tests (no API key needed)

```bash
python -m unittest discover -s tests -v
```

## Project layout

```
autofix/agent.py    planning + action loop + verification guard
autofix/tools.py    sandboxed tools, fault injector
autofix/llm.py      LLM client: retries, JSON self-repair
autofix/report.py   Markdown/JSON report
autofix/cli.py      command line
samples/            three buggy programs (own test data)
tests/              offline unit tests with a scripted fake LLM
docs/               architecture diagram + write-up
```

## Assumptions and simulated parts

- "Failure injection" is simulated on purpose (`--inject-failure`) to show recovery.
- Sample bugs are hand-written; each file ends with a protected `CHECKS` section the agent may not edit.
- Execution happens in a subprocess with a timeout; this is not a hardened security sandbox.

See `docs/architecture.md` for the diagram and `docs/writeup.md` for design decisions and limitations.
