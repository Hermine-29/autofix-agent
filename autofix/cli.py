"""Command line interface:  python -m autofix "<goal>" --workdir samples"""
import argparse
import shutil
import time
from pathlib import Path

from .agent import AutoFixAgent
from .config import Settings
from .llm import LLMClient
from .logger import TraceLogger
from .report import save
from .tools import FaultInjector, Toolbox


def parse_faults(items: list[str]) -> dict[str, int]:
    spec = {}
    for item in items:
        name, _, count = item.partition(":")
        spec[name] = int(count or 1)
    return spec


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="autofix", description="Autonomous Python bug-fixing agent")
    p.add_argument("goal", help='e.g. "Fix buggy_average.py so all its checks pass"')
    p.add_argument("--workdir", default="samples", help="folder with the .py files (copied, never modified)")
    p.add_argument("--inject-failure", action="append", default=[], metavar="TOOL[:N]",
                   help="make a tool fail N times, e.g. run_python:1, to demo recovery")
    p.add_argument("--out", default="runs", help="where transcripts and reports are saved")
    args = p.parse_args(argv)

    settings = Settings.from_env()
    run_dir = Path(args.out) / time.strftime("%Y%m%d-%H%M%S")
    sandbox = run_dir / "workspace"
    shutil.copytree(args.workdir, sandbox, ignore=shutil.ignore_patterns("__pycache__"))

    log = TraceLogger(run_dir / "transcript.txt")
    tools = Toolbox(sandbox, timeout=settings.tool_timeout,
                    faults=FaultInjector(parse_faults(args.inject_failure)))
    agent = AutoFixAgent(LLMClient(settings), tools, settings.max_steps, log)
    result = agent.run(args.goal)
    save(result, run_dir)
    print(f"\nSaved transcript + report to {run_dir}/")
    return 0 if result.status == "success" else 1
