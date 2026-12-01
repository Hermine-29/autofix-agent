"""Settings, read from environment variables (or a .env file)."""
import os
from dataclasses import dataclass
from pathlib import Path


def _load_dotenv(path: Path = Path(".env")) -> None:
    """Tiny .env loader so beginners do not need an extra package."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass
class Settings:
    api_key: str
    base_url: str
    model: str
    max_steps: int = 12          # hard stop so the agent can never loop forever
    tool_timeout: int = 10       # seconds allowed for any executed program
    llm_retries: int = 3         # retries for network / rate-limit errors

    @classmethod
    def from_env(cls) -> "Settings":
        _load_dotenv()
        key = os.environ.get("LLM_API_KEY", "")
        if not key:
            raise SystemExit(
                "LLM_API_KEY is not set. Copy .env.example to .env and paste your key."
            )
        return cls(
            api_key=key,
            base_url=os.environ.get("LLM_BASE_URL", "https://api.groq.com/openai/v1"),
            model=os.environ.get("LLM_MODEL", "openai/gpt-oss-120b"),
            max_steps=int(os.environ.get("MAX_STEPS", "12")),
            tool_timeout=int(os.environ.get("TOOL_TIMEOUT", "10")),
        )
