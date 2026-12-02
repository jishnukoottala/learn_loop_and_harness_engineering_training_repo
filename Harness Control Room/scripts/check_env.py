"""Report required environment-variable presence without revealing values."""
from __future__ import annotations

import os

from dotenv import load_dotenv

NAMES = ("OPENAI_API_KEY", "OPENAI_MODEL", "OPENAI_MODELS", "MAX_OPENAI_CALLS")


def main() -> None:
    """Load dotenv and report only presence and character length."""
    load_dotenv()
    for name in NAMES:
        value = os.environ.get(name)
        print(f"{name}: set (length {len(value)})" if value else f"{name}: missing")


if __name__ == "__main__":
    main()
