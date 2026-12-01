"""The agent's tools. All file access is confined to one sandbox folder.

Tools:  list_files, read_file, write_file, run_python
The registry never lets an exception escape: every failure becomes a
ToolResult(ok=False, ...) that the agent can read and react to.
"""
import difflib
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

# Files may contain this line. Everything from it to the end is the "checks"
# section; the agent may not change it (otherwise it could cheat by weakening tests).
PROTECTED_MARKER = "# --- CHECKS (do not edit below) ---"
MAX_OUTPUT_CHARS = 2000


class ToolError(Exception):
    """A tool failed in an expected way (bad path, timeout, ...)."""


@dataclass
class ToolResult:
    ok: bool
    output: str
    meta: dict = field(default_factory=dict)


class FaultInjector:
    """Deliberately breaks tools so we can demonstrate error recovery.

    spec example: {"run_python": 1} -> the first run_python call 'times out'.
    """

    def __init__(self, spec: dict[str, int] | None = None):
        self.remaining = dict(spec or {})

    def maybe_fail(self, tool: str) -> None:
        if self.remaining.get(tool, 0) > 0:
            self.remaining[tool] -= 1
            raise ToolError(f"[INJECTED FAULT] {tool} timed out (simulated)")


def _clip(text: str) -> str:
    return text if len(text) <= MAX_OUTPUT_CHARS else text[:MAX_OUTPUT_CHARS] + "\n...[truncated]"


class Toolbox:
    def __init__(self, root: Path, timeout: int = 10, faults: FaultInjector | None = None):
        self.root = Path(root).resolve()
        self.timeout = timeout
        self.faults = faults or FaultInjector()
        self.original = {p.name: p.read_text() for p in self.root.glob("*.py")}
        self.tools = {
            "list_files": self.list_files,
            "read_file": self.read_file,
            "write_file": self.write_file,
            "run_python": self.run_python,
        }

    # ---- public entry point -------------------------------------------------
    def call(self, name: str, args: dict) -> ToolResult:
        if name not in self.tools:
            return ToolResult(False, f"Unknown tool '{name}'. Valid tools: {sorted(self.tools)}")
        try:
            self.faults.maybe_fail(name)
            return self.tools[name](**args)
        except ToolError as exc:
            return ToolResult(False, str(exc))
        except TypeError as exc:
            return ToolResult(False, f"Bad arguments for {name}: {exc}")
        except Exception as exc:  # last-resort safety net
            return ToolResult(False, f"Unexpected error in {name}: {exc!r}")

    # ---- helpers ----------------------------------------------------------------
    def _resolve(self, path: str) -> Path:
        full = (self.root / path).resolve()
        if self.root not in full.parents and full != self.root:
            raise ToolError(f"Path '{path}' is outside the sandbox")
        return full

    # ---- tools ------------------------------------------------------------------
    def list_files(self) -> ToolResult:
        names = sorted(p.name for p in self.root.iterdir() if p.is_file() and p.suffix == ".py")
        return ToolResult(True, "\n".join(names) or "(no .py files)")

    def read_file(self, path: str) -> ToolResult:
        full = self._resolve(path)
        if not full.is_file():
            raise ToolError(f"File not found: {path}")
        return ToolResult(True, _clip(full.read_text()))

    def write_file(self, path: str, content: str) -> ToolResult:
        full = self._resolve(path)
        if not full.is_file():
            raise ToolError(f"Can only overwrite existing files; not found: {path}")
        old = full.read_text()
        note = ""
        if PROTECTED_MARKER in old:
            if PROTECTED_MARKER not in content:
                raise ToolError(
                    "Refused: your file is missing the line "
                    f"'{PROTECTED_MARKER}'. Keep that line and the CHECKS section after it."
                )
            # Keep the agent's code, but always restore the original CHECKS section,
            # so the tests can never be weakened (and tiny formatting slips are harmless).
            head = content.split(PROTECTED_MARKER, 1)[0]
            old_tail = old.split(PROTECTED_MARKER, 1)[1]
            restored = head + PROTECTED_MARKER + old_tail
            if restored != content:
                note = " (CHECKS section was restored to its original text)"
            content = restored
        full.write_text(content)
        return ToolResult(True, f"Wrote {len(content)} characters to {path}{note}")

    def run_python(self, path: str) -> ToolResult:
        full = self._resolve(path)
        if not full.is_file():
            raise ToolError(f"File not found: {path}")
        try:
            proc = subprocess.run(
                [sys.executable, str(full)], cwd=self.root, capture_output=True,
                text=True, timeout=self.timeout,
            )
        except subprocess.TimeoutExpired:
            raise ToolError(f"{path} exceeded the {self.timeout}s time limit (possible infinite loop)")
        out = f"exit_code: {proc.returncode}\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
        return ToolResult(True, _clip(out), meta={"exit_code": proc.returncode})

    # ---- reporting ----------------------------------------------------------------
    def diff(self) -> str:
        chunks = []
        for name, before in self.original.items():
            after = (self.root / name).read_text()
            if before != after:
                chunks.extend(difflib.unified_diff(
                    before.splitlines(keepends=True), after.splitlines(keepends=True),
                    fromfile=f"a/{name}", tofile=f"b/{name}"))
        return "".join(chunks)
