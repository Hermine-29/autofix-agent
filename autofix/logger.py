"""Prints every event to the screen AND saves it to a transcript file."""
from pathlib import Path


class TraceLogger:
    def __init__(self, path: Path | None = None):
        self.path = path
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("")

    def event(self, tag: str, text: str = "") -> None:
        line = f"[{tag}] {text}".rstrip()
        print(line)
        if self.path:
            with self.path.open("a") as fh:
                fh.write(line + "\n")
