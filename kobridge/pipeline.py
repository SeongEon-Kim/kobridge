"""End-to-end pipelines: A (Korean -> Claude direct) vs B (KoBridge full)."""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Literal

from . import claude_code_client as claude_client
from . import compiler, summarizer
from .tokens import Usage, UsageBundle


@dataclass
class StepLog:
    name: str
    model: str
    input_tokens: int
    output_tokens: int
    latency_ms: int
    text_out: str
    actual_cost_usd: float | None = None


@dataclass
class PipelineResult:
    variant: Literal["A_baseline", "B_kobridge"]
    input_ko: str
    steps: list[StepLog] = field(default_factory=list)
    final_output: str = ""
    usage: UsageBundle = field(default_factory=UsageBundle)
    total_latency_ms: int = 0
    # B-pipeline only: intermediate English Agent-ready prompt sent to Claude
    intermediate_en: str | None = None
    # B-pipeline only: raw English output from Claude before Korean summarization
    claude_output_en: str | None = None

    @property
    def total_input_tokens(self) -> int:
        return self.usage.total_input_tokens

    @property
    def total_output_tokens(self) -> int:
        return self.usage.total_output_tokens

    @property
    def total_tokens(self) -> int:
        return self.usage.total_tokens

    @property
    def total_cost_usd(self) -> float:
        return self.usage.total_cost_usd


def run_baseline_a(
    korean_text: str,
    *,
    claude_model: str | None = None,
) -> PipelineResult:
    """A안: 한국어 입력을 Claude에 그대로 전달."""
    model = claude_model or claude_client.DEFAULT_MODEL
    result = PipelineResult(variant="A_baseline", input_ko=korean_text)

    t0 = time.perf_counter()
    response = claude_client.call(korean_text, model=model)
    latency = int((time.perf_counter() - t0) * 1000)

    text_out = "".join(
        block.text for block in response.content if getattr(block, "type", None) == "text"
    )

    usage = Usage(
        model=model,
        input_tokens=response.usage.input_tokens,
        output_tokens=response.usage.output_tokens,
        actual_cost_usd=getattr(response, "actual_cost_usd", None),
    )
    result.usage.add(usage)
    result.steps.append(
        StepLog(
            name="claude_call",
            model=model,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            latency_ms=latency,
            text_out=text_out,
            actual_cost_usd=usage.actual_cost_usd,
        )
    )
    result.final_output = text_out
    result.total_latency_ms = latency
    return result


def run_kobridge_b(
    korean_text: str,
    *,
    mode: compiler.Mode | str = compiler.Mode.TRANSLATION,
    claude_model: str | None = None,
    final_step: str = "translate",
) -> PipelineResult:
    """B안: 한국어 → Solar 영어 번역 → Claude Code → Solar 한국어 번역.

    Default behavior is a transparent bilingual wrapper around Claude Code:
    - mode=TRANSLATION → Korean is rendered as natural English (no spec
      restructuring)
    - final_step="translate" → Claude's English response is faithfully
      rendered as Korean (no 5-field summary)

    Opt-in to the old "Agent spec compiler + structured summary" behavior with
    mode=Mode.AGENT, final_step="summarize".
    """
    model = claude_model or claude_client.DEFAULT_MODEL
    result = PipelineResult(variant="B_kobridge", input_ko=korean_text)
    pipe_start = time.perf_counter()

    # Step 1: Solar KO -> EN Agent-ready
    t0 = time.perf_counter()
    compiled = compiler.compile(korean_text, mode=mode)
    s1_latency = int((time.perf_counter() - t0) * 1000)
    u1 = Usage(
        model="solar-pro2",
        input_tokens=compiled.prompt_tokens,
        output_tokens=compiled.completion_tokens,
    )
    result.usage.add(u1)
    result.steps.append(
        StepLog(
            name="solar_compile",
            model="solar-pro2",
            input_tokens=u1.input_tokens,
            output_tokens=u1.output_tokens,
            latency_ms=s1_latency,
            text_out=compiled.output_en,
        )
    )
    result.intermediate_en = compiled.output_en

    # Step 2: Claude call with English Agent-ready prompt
    t0 = time.perf_counter()
    claude_resp = claude_client.call(compiled.output_en, model=model)
    s2_latency = int((time.perf_counter() - t0) * 1000)
    claude_text = "".join(
        block.text for block in claude_resp.content if getattr(block, "type", None) == "text"
    )
    u2 = Usage(
        model=model,
        input_tokens=claude_resp.usage.input_tokens,
        output_tokens=claude_resp.usage.output_tokens,
        actual_cost_usd=getattr(claude_resp, "actual_cost_usd", None),
    )
    result.usage.add(u2)
    result.steps.append(
        StepLog(
            name="claude_call",
            model=model,
            input_tokens=u2.input_tokens,
            output_tokens=u2.output_tokens,
            latency_ms=s2_latency,
            text_out=claude_text,
            actual_cost_usd=u2.actual_cost_usd,
        )
    )
    result.claude_output_en = claude_text

    # Step 3: Solar EN -> KO (translate by default; summarize if explicitly requested)
    t0 = time.perf_counter()
    if final_step == "summarize":
        ko_result = summarizer.summarize_ko(claude_text)
        step_name = "solar_summarize_ko"
    else:
        ko_result = summarizer.translate_to_ko(claude_text)
        step_name = "solar_translate_ko"
    s3_latency = int((time.perf_counter() - t0) * 1000)
    u3 = Usage(
        model="solar-pro2",
        input_tokens=ko_result.prompt_tokens,
        output_tokens=ko_result.completion_tokens,
    )
    result.usage.add(u3)
    result.steps.append(
        StepLog(
            name=step_name,
            model="solar-pro2",
            input_tokens=u3.input_tokens,
            output_tokens=u3.output_tokens,
            latency_ms=s3_latency,
            text_out=ko_result.output_ko,
        )
    )
    result.final_output = ko_result.output_ko
    result.total_latency_ms = int((time.perf_counter() - pipe_start) * 1000)
    return result
