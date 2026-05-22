"""English -> Korean translation / summarization for KoBridge output stage.

- `translate_to_ko`: literal, structure-preserving translation (DEFAULT for B pipeline).
- `summarize_ko`: opinionated 5-field structured summary (opt-in / legacy).
"""
from __future__ import annotations

from dataclasses import dataclass

from . import prompts, solar_client


@dataclass
class TranslateResult:
    input_en: str
    output_ko: str
    reasoning_effort: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int


# Backwards-compatible alias — existing callers using SummarizeResult name still work.
SummarizeResult = TranslateResult


def translate_to_ko(english_text: str, *, reasoning_effort: str = "low") -> TranslateResult:
    """Translate Claude's English response into natural Korean while preserving
    structure, code blocks, and identifiers. Does NOT restructure into 5 fields.
    """
    if not english_text or not english_text.strip():
        raise ValueError("Empty input.")

    response = solar_client.chat(
        system=prompts.SYSTEM_KO_TRANSLATION,
        user=english_text,
        reasoning_effort=reasoning_effort,
    )
    output = response.choices[0].message.content or ""
    usage = response.usage
    return TranslateResult(
        input_en=english_text,
        output_ko=output,
        reasoning_effort=reasoning_effort,
        prompt_tokens=usage.prompt_tokens,
        completion_tokens=usage.completion_tokens,
        total_tokens=usage.total_tokens,
    )


def summarize_ko(english_text: str, *, reasoning_effort: str = "low") -> TranslateResult:
    """Legacy 5-field structured Korean summary (수행한 작업/변경된 내용/남은 이슈/
    사용자가 확인해야 할 부분/다음 액션). Use `translate_to_ko` for faithful
    translation; this one restructures.
    """
    if not english_text or not english_text.strip():
        raise ValueError("Empty input.")

    response = solar_client.chat(
        system=prompts.SYSTEM_KO_SUMMARY,
        user=english_text,
        reasoning_effort=reasoning_effort,
    )
    output = response.choices[0].message.content or ""
    usage = response.usage
    return TranslateResult(
        input_en=english_text,
        output_ko=output,
        reasoning_effort=reasoning_effort,
        prompt_tokens=usage.prompt_tokens,
        completion_tokens=usage.completion_tokens,
        total_tokens=usage.total_tokens,
    )
