"""Smoke tests: each Solar mode + Korean summary returns non-empty output.

Skips Claude/pipeline tests if ANTHROPIC_API_KEY is missing.
"""
from __future__ import annotations

import os
import re
import sys

from kobridge import Mode, compile, summarize_ko

HANGUL = re.compile(r"[가-힯]")


def check(name: str, cond: bool, msg: str = "") -> None:
    status = "PASS" if cond else "FAIL"
    print(f"[{status}] {name}{(': ' + msg) if msg else ''}")
    if not cond:
        sys.exit(1)


def test_translation_mode() -> None:
    r = compile("안녕하세요. 오늘 날씨가 좋네요.", mode=Mode.TRANSLATION)
    check("translation: non-empty", bool(r.output_en.strip()))
    check("translation: no Korean leak", not r.has_korean_leak, r.output_en[:80])
    check("translation: usage > 0", r.total_tokens > 0)


def test_spec_mode() -> None:
    r = compile("간단한 todo 앱을 만들어줘. 추가, 삭제, 완료 표시 기능이 필요해.", mode=Mode.SPEC)
    check("spec: non-empty", bool(r.output_en.strip()))
    check("spec: no Korean leak", not r.has_korean_leak)
    check("spec: has Requirements section", "Requirements" in r.output_en)


def test_agent_mode() -> None:
    r = compile("로그인 기능 만들어줘. 회원가입도 되고 에러 메시지도 잘 나오게 해줘.", mode=Mode.AGENT)
    check("agent: non-empty", bool(r.output_en.strip()))
    check("agent: no Korean leak", not r.has_korean_leak)
    check("agent: has Task Goal", "Task Goal" in r.output_en)
    check("agent: has Acceptance Criteria", "Acceptance Criteria" in r.output_en)


def test_summarize_ko() -> None:
    eng = (
        "Implemented signup and login pages. Added email/password validation. "
        "Existing tests pass. Note: rate limiting was not added — recommend adding it next."
    )
    r = summarize_ko(eng)
    check("summary: non-empty", bool(r.output_ko.strip()))
    check("summary: contains Korean", bool(HANGUL.search(r.output_ko)))
    check("summary: has '수행한 작업 요약' section", "수행한 작업 요약" in r.output_ko)


def test_rejects_non_korean_input() -> None:
    try:
        compile("hello world, no Korean here", mode=Mode.TRANSLATION)
    except ValueError:
        check("validation: rejects non-Korean input", True)
        return
    check("validation: rejects non-Korean input", False, "did not raise")


def test_pipeline_b_minimal() -> None:
    """Optional: run B pipeline end-to-end if Anthropic key present."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("[SKIP] pipeline_b (ANTHROPIC_API_KEY not set)")
        return
    from kobridge import run_kobridge_b

    r = run_kobridge_b("아주 짧은 인사말 한 줄만 출력해줘.", mode=Mode.AGENT)
    check("pipeline B: 3 steps", len(r.steps) == 3)
    check("pipeline B: final non-empty", bool(r.final_output.strip()))
    check("pipeline B: cost > 0", r.total_cost_usd > 0)


def main() -> int:
    print("=== KoBridge smoke tests ===")
    test_translation_mode()
    test_spec_mode()
    test_agent_mode()
    test_summarize_ko()
    test_rejects_non_korean_input()
    test_pipeline_b_minimal()
    print("\nAll smoke tests passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
