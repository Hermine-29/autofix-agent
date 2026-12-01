"""Turns a RunResult into a JSON file and a readable Markdown report."""
import json
from pathlib import Path

from .agent import RunResult


def to_markdown(r: RunResult) -> str:
    lines = [f"# AutoFix Report", "", f"**Goal:** {r.goal}", "",
             f"**Outcome:** `{r.status}`  |  **Steps:** {len(r.steps)}  |  "
             f"**Time:** {r.seconds}s  |  **Code crashes diagnosed:** {r.code_failures}", "",
             "## Plan"]
    lines += [f"{i}. {s}" for i, s in enumerate(r.plan, 1)]
    if r.assumptions:
        lines += ["", "## Assumptions"] + [f"- {a}" for a in r.assumptions]
    lines += ["", "## What the agent did", "", "| # | Action | OK | Why |", "|---|--------|----|-----|"]
    for s in r.steps:
        why = s.thought.replace("|", "/")[:110]
        lines.append(f"| {s.n} | `{s.action}` | {'yes' if s.ok else 'NO'} | {why} |")
    lines += ["", "## Failures and recovery"]
    if r.failures:
        lines += [f"- Failure: {f}" for f in r.failures]
        lines += [f"- Recovery: {x}" for x in r.recoveries] or ["- (no recovery recorded)"]
    else:
        lines.append("- No tool failures occurred.")
    lines += ["", "## Final summary", "", r.summary or "(none)", "", "## Code changes", "",
              "```diff", r.diff or "(no changes)", "```", ""]
    return "\n".join(lines)


def save(r: RunResult, folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "report.json").write_text(json.dumps(r.to_dict(), indent=2))
    (folder / "report.md").write_text(to_markdown(r))
