# AutoFix - Write-up

**What it is.** A command-line agent that receives a goal such as "Fix buggy\_average.py so its
checks pass", plans, and then reads, runs and edits Python files until the checks pass. It uses
four tools (`list\_files`, `read\_file`, `write\_file`, `run\_python`) and produces a Markdown + JSON
report with a diff. I chose this domain (from Appendix A: code-quality issues and fixes) because
success is objectively measurable - the program either exits with code 0 or it does not - and it
needs no external dataset: the buggy programs in `samples/` are my own synthetic inputs.

**Design decisions.**

1. *Plan first, then act.* The plan is requested in a separate LLM call and printed before any tool runs.
2. *A single JSON protocol.* The LLM must answer `{thought, action, args}`; invalid JSON is shown back to the model so it repairs itself.
3. *Errors are observations, not crashes.* Every tool returns `ok/output`; failures go back to the LLM, which adapts.
4. *Verification guard.* The agent cannot declare victory unless a run after its last edit exited with 0. This stops the typical "I fixed it!" hallucination.
5. *Safety.* Files are edited in a copy; paths cannot escape the sandbox; programs run in a subprocess with a timeout; the CHECKS section of each file is write-protected so the agent cannot cheat by weakening tests.
6. *Provider-agnostic.* Any OpenAI-compatible API works by changing two environment variables.

**Failure handling shown.** (a) A deliberately injected `run\_python` timeout (`--inject-failure run\_python:1`); (b) the real program crashing (NameError, ZeroDivisionError) which the agent diagnoses from stderr; (c) rejected `finish`; (d) invalid model JSON; (e) LLM network errors with backoff. Offline unit tests (`python -m unittest discover -s tests`) cover the loop, guard, sandbox, protection and timeout using a scripted fake LLM.

**Limitations.** Only single-file Python bugs; the whole file is rewritten on each edit (fine for small files, wasteful for large ones); no long-term memory; the result quality depends on the chosen model; the timeout sandbox is not a security boundary against hostile code (a container would be needed).

**With more time.** Patch-style edits instead of full rewrites; run a project's real test suite and multi-file repos; a web-search tool for unfamiliar error messages; an evaluation harness measuring success rate and steps across many generated buggy programs; token/cost tracking; Docker sandboxing.

\*\*Results.\*\* Across three real runs (gpt-oss-120b via Groq) the agent succeeded 3/3 in 6-7 steps (31-87 s).

In run 1 the verification guard rejected two premature "finish" attempts; in run 3 an injected run\_python

timeout was recovered from on the next step. Limitation observed: the up-front plans are generic (e.g.

they mention committing code or assume a test suite), so the useful reasoning happens in the action loop.

