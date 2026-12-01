"""The agent: plan -> act -> observe -> self-correct -> report.

Control flow (see docs/architecture.md):
  1. OBSERVE  list the files in the sandbox
  2. PLAN     ask the LLM for a visible step-by-step plan
  3. LOOP     LLM picks a tool -> we run it -> result goes back to the LLM
              (errors are fed back too, so the LLM can adapt)
  4. GUARD    "finish" is only accepted if the code was verified by a passing run
  5. REPORT   structured result (JSON + Markdown)
"""
import json
import time
from dataclasses import asdict, dataclass, field

from .llm import LLMError
from .logger import TraceLogger
from .tools import Toolbox

SYSTEM_PROMPT = """You are AutoFix, an autonomous debugging agent. You fix bugs in Python \
files inside a sandbox folder.

Actions (choose exactly one per turn). These are NOT native function calls: never use
function/tool calling, just write the JSON text described below.
Available actions:
  list_files {}                          -> list .py files
  read_file  {"path": "x.py"}            -> file contents
  write_file {"path": "x.py", "content": "<COMPLETE new file text>"}
  run_python {"path": "x.py"}            -> exit code, stdout, stderr
  finish     {"summary": "what you fixed and why"}

Reply with ONE JSON object and nothing else:
{"thought": "short reasoning", "action": "<tool name>", "args": {...}}

Rules:
- Read a file and run it before editing.
- Make minimal fixes. Never edit the CHECKS section at the bottom of a file; fix the code above it.
- After every edit, run the file again.
- Only call finish after run_python shows exit_code 0 following your last edit.
- If an action returns an error, read it and adapt (retry, or try another approach)."""

PLAN_PROMPT = """Goal from the user: {goal}

Files in the sandbox:
{files}

Before acting, write a short plan. Reply with ONLY this JSON:
{{"plan": ["step 1", "step 2", "..."], "assumptions": ["..."]}}"""


@dataclass
class Step:
    n: int
    thought: str
    action: str
    args_preview: str
    ok: bool
    observation: str


@dataclass
class RunResult:
    goal: str
    status: str = "running"            # success | gave_up | failed
    plan: list = field(default_factory=list)
    assumptions: list = field(default_factory=list)
    steps: list = field(default_factory=list)
    failures: list = field(default_factory=list)      # tool errors seen
    recoveries: list = field(default_factory=list)    # how each was overcome
    code_failures: int = 0                            # times the buggy code crashed
    summary: str = ""
    diff: str = ""
    seconds: float = 0.0

    def to_dict(self) -> dict:
        return asdict(self)


def _preview(args: dict, limit: int = 160) -> str:
    text = json.dumps(args, ensure_ascii=False)
    return text if len(text) <= limit else text[:limit] + "...}"


class AutoFixAgent:
    def __init__(self, llm, tools: Toolbox, max_steps: int, log: TraceLogger):
        self.llm, self.tools, self.max_steps, self.log = llm, tools, max_steps, log

    # ---- phase 2: planning --------------------------------------------------
    def _make_plan(self, goal: str, files: str) -> dict:
        msgs = [{"role": "system", "content": "You plan debugging work. Reply with JSON only."},
                {"role": "user", "content": PLAN_PROMPT.format(goal=goal, files=files)}]
        plan = self.llm.complete_json(msgs)
        if not isinstance(plan.get("plan"), list) or not plan["plan"]:
            raise LLMError("planner returned no plan")
        return plan

    # ---- main entry ---------------------------------------------------------
    def run(self, goal: str) -> RunResult:
        t0 = time.time()
        result = RunResult(goal=goal)
        self.log.event("GOAL", goal)

        listing = self.tools.call("list_files", {})
        self.log.event("OBSERVE", f"files in sandbox: {listing.output.replace(chr(10), ', ')}")

        try:
            plan = self._make_plan(goal, listing.output)
        except LLMError as exc:
            result.status, result.summary = "failed", f"Could not create a plan: {exc}"
            self.log.event("FAILED", result.summary)
            result.seconds = round(time.time() - t0, 1)
            return result
        result.plan, result.assumptions = plan["plan"], plan.get("assumptions", [])
        self.log.event("PLAN")
        for i, step in enumerate(result.plan, 1):
            self.log.event(f"  {i}", str(step))
        for a in result.assumptions:
            self.log.event("ASSUMPTION", str(a))

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Goal: {goal}\nFiles: {listing.output}\n"
                                        f"Your plan: {json.dumps(result.plan)}\nBegin."},
        ]
        verified = False          # True only after a passing run that follows the last edit
        pending = {}              # tool name -> step number of an unrecovered failure

        for n in range(1, self.max_steps + 1):
            try:
                decision = self.llm.complete_json(messages)
            except LLMError as exc:
                result.status, result.summary = "failed", f"LLM unavailable: {exc}"
                self.log.event("FAILED", result.summary)
                break

            action = decision.get("action")
            args = decision.get("args") if isinstance(decision.get("args"), dict) else {}
            thought = str(decision.get("thought", ""))
            self.log.event(f"STEP {n}", f"thought: {thought}")
            self.log.event("  ACTION", f"{action} {_preview(args)}")
            messages.append({"role": "assistant", "content": json.dumps(decision)})

            if action == "finish":
                if not verified:
                    obs = ("REJECTED: you may only finish after run_python exits with code 0 "
                           "following your last edit. Run the file now.")
                    self.log.event("  GUARD", obs)
                    result.steps.append(Step(n, thought, "finish", _preview(args), False, obs))
                    messages.append({"role": "user", "content": f"Observation: {obs}"})
                    continue
                result.status, result.summary = "success", str(args.get("summary", ""))
                self.log.event("  FINISH", result.summary)
                result.steps.append(Step(n, thought, "finish", _preview(args), True, "accepted"))
                break

            res = self.tools.call(str(action), args)
            first_line = res.output.splitlines()[0] if res.output else ""
            self.log.event("  RESULT", f"ok={res.ok} {first_line}")

            if not res.ok:
                result.failures.append(f"step {n}: {action} -> {res.output}")
                pending[str(action)] = n
                self.log.event("  RECOVER", "tool error will be shown to the agent so it can adapt")
            elif str(action) in pending:
                result.recoveries.append(
                    f"{action} failed at step {pending.pop(str(action))}, succeeded at step {n}")

            if res.ok and action == "write_file":
                verified = False
            if res.ok and action == "run_python":
                code = res.meta.get("exit_code")
                verified = code == 0
                if code != 0:
                    result.code_failures += 1
                    self.log.event("  OBSERVE", f"program failed (exit {code}); agent will diagnose")

            result.steps.append(Step(n, thought, str(action), _preview(args), res.ok, res.output))
            messages.append({"role": "user", "content": f"Observation (ok={res.ok}):\n{res.output}"})
        else:
            result.status = "gave_up"
            result.summary = f"Step limit ({self.max_steps}) reached before the fix was verified."
            self.log.event("GAVE UP", result.summary)

        result.diff = self.tools.diff()
        result.seconds = round(time.time() - t0, 1)
        self.log.event("DONE", f"status={result.status} in {result.seconds}s")
        return result
