"""The agent's instructions. The text never varies, so the provider can cache it."""

import hashlib
from pathlib import Path
from typing import Final

SYSTEM_PROMPT: Final = (Path(__file__).parent / "system_prompt.md").read_text(encoding="utf-8")

# Recorded with every run, so that a result can be traced to the words that caused it.
PROMPT_VERSION: Final = hashlib.sha256(SYSTEM_PROMPT.encode()).hexdigest()[:12]
