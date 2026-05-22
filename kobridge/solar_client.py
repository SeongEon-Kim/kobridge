"""Upstage Solar client (OpenAI-compatible). Singleton."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

_PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(_PROJECT_ROOT / ".env")

BASE_URL = "https://api.upstage.ai/v1/solar"
MODEL = "solar-pro2"


@lru_cache(maxsize=1)
def get_solar() -> OpenAI:
    key = os.environ.get("UPSTAGE_API_KEY")
    if not key:
        raise RuntimeError(
            "UPSTAGE_API_KEY not set. Add it to .env at the project root."
        )
    return OpenAI(api_key=key, base_url=BASE_URL)


def chat(
    system: str,
    user: str,
    *,
    reasoning_effort: str = "low",
    temperature: float = 0.1,
    max_tokens: int = 4096,
):
    """One-shot chat completion. Returns the raw response object."""
    client = get_solar()
    return client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        temperature=temperature,
        max_tokens=max_tokens,
        extra_body={"reasoning_effort": reasoning_effort},
    )
