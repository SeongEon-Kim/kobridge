"""Run A/B pipelines over a task list and emit markdown + JSON reports."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

from . import claude_code_client as claude_client
from . import compiler, pipeline
from .tasks import BenchmarkTask


@dataclass
class TaskOutcome:
    task: BenchmarkTask
    a: pipeline.PipelineResult
    b: pipeline.PipelineResult


@dataclass
class BenchmarkReport:
    started_at: str
    claude_model: str
    mode: str
    outcomes: list[TaskOutcome] = field(default_factory=list)


def run_benchmark(
    tasks: list[BenchmarkTask],
    *,
    claude_model: str | None = None,
    mode: compiler.Mode | str = compiler.Mode.AGENT,
) -> BenchmarkReport:
    import sys
    import time
    model = claude_model or claude_client.DEFAULT_MODEL
    mode = compiler.Mode(mode) if not isinstance(mode, compiler.Mode) else mode
    report = BenchmarkReport(
        started_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        claude_model=model,
        mode=mode.value,
    )
    for i, task in enumerate(tasks, 1):
        print(f"[{i}/{len(tasks)}] {task.id}: running A...", file=sys.stderr, flush=True)
        t0 = time.perf_counter()
        try:
            a = pipeline.run_baseline_a(task.korean_input, claude_model=model)
            print(f"    A done in {time.perf_counter()-t0:.1f}s, in={a.total_input_tokens} out={a.total_output_tokens} ${a.total_cost_usd:.4f}",
                  file=sys.stderr, flush=True)
        except Exception as e:
            print(f"    A FAILED: {e}", file=sys.stderr, flush=True)
            continue
        print(f"[{i}/{len(tasks)}] {task.id}: running B...", file=sys.stderr, flush=True)
        t0 = time.perf_counter()
        try:
            b = pipeline.run_kobridge_b(task.korean_input, mode=mode, claude_model=model)
            print(f"    B done in {time.perf_counter()-t0:.1f}s, in={b.total_input_tokens} out={b.total_output_tokens} ${b.total_cost_usd:.4f}",
                  file=sys.stderr, flush=True)
        except Exception as e:
            print(f"    B FAILED: {e}", file=sys.stderr, flush=True)
            continue
        report.outcomes.append(TaskOutcome(task=task, a=a, b=b))
    return report


def _fmt_usd(x: float) -> str:
    return f"${x:.4f}"


def _delta_pct(a: int, b: int) -> str:
    if a == 0:
        return "n/a"
    return f"{(b - a) / a * 100:+.1f}%"


def render_markdown(report: BenchmarkReport) -> str:
    lines: list[str] = []
    lines.append("# KoBridge Benchmark Report")
    lines.append("")
    lines.append(f"- 실행 시각: {report.started_at}")
    lines.append(f"- Claude 모델: `{report.claude_model}`")
    lines.append(f"- B 파이프라인 모드: `{report.mode}`")
    lines.append("- 비용은 PRICING 추정치 기준 (절대값이 아닌 비교용)")
    lines.append("")

    # Summary table (one row per task)
    lines.append("## 요약 (Task × Pipeline)")
    lines.append("")
    lines.append(
        "| Task | A 입력 tok | A 출력 tok | A 비용 | B 총 입력 tok | B 총 출력 tok | B 비용 | 토큰 Δ(B-A) | 비용 Δ(B-A) |"
    )
    lines.append(
        "|------|-----------|-----------|--------|---------------|---------------|--------|-------------|-------------|"
    )
    for o in report.outcomes:
        a, b = o.a, o.b
        lines.append(
            f"| `{o.task.id}` "
            f"| {a.total_input_tokens} "
            f"| {a.total_output_tokens} "
            f"| {_fmt_usd(a.total_cost_usd)} "
            f"| {b.total_input_tokens} "
            f"| {b.total_output_tokens} "
            f"| {_fmt_usd(b.total_cost_usd)} "
            f"| {_delta_pct(a.total_tokens, b.total_tokens)} "
            f"| {_delta_pct_float(a.total_cost_usd, b.total_cost_usd)} |"
        )
    lines.append("")

    # Per-task details
    for o in report.outcomes:
        lines.append(f"## {o.task.id} — {o.task.title}")
        lines.append("")
        lines.append("### 원본 한국어 입력")
        lines.append("```")
        lines.append(o.task.korean_input)
        lines.append("```")
        lines.append("")

        lines.append("### A안 (한국어 → Claude 직행)")
        lines.append("")
        lines.append(f"- 토큰: 입력 {o.a.total_input_tokens} / 출력 {o.a.total_output_tokens}")
        lines.append(f"- 비용: {_fmt_usd(o.a.total_cost_usd)}")
        lines.append(f"- Latency: {o.a.total_latency_ms} ms")
        lines.append("")
        lines.append("**Claude 응답:**")
        lines.append("")
        lines.append("````")
        lines.append(o.a.final_output)
        lines.append("````")
        lines.append("")

        lines.append("### B안 (KoBridge: Solar → Claude → Solar 한국어 요약)")
        lines.append("")
        for step in o.b.steps:
            lines.append(
                f"- **{step.name}** (`{step.model}`): "
                f"in={step.input_tokens}, out={step.output_tokens}, {step.latency_ms} ms"
            )
        lines.append(
            f"- **총합**: 입력 {o.b.total_input_tokens} / 출력 {o.b.total_output_tokens} "
            f"/ 비용 {_fmt_usd(o.b.total_cost_usd)} / latency {o.b.total_latency_ms} ms"
        )
        lines.append("")
        lines.append("**Step 1 — Solar Agent-ready 변환 (한국어 → 영어 명세):**")
        lines.append("")
        lines.append("````")
        lines.append(o.b.intermediate_en or "")
        lines.append("````")
        lines.append("")
        lines.append("**Step 2 — Claude 응답 (영어):**")
        lines.append("")
        lines.append("````")
        lines.append(o.b.claude_output_en or "")
        lines.append("````")
        lines.append("")
        lines.append("**Step 3 — Solar 한국어 요약 (최종 출력):**")
        lines.append("")
        lines.append("````")
        lines.append(o.b.final_output)
        lines.append("````")
        lines.append("")

    return "\n".join(lines)


def _delta_pct_float(a: float, b: float) -> str:
    if a == 0:
        return "n/a"
    return f"{(b - a) / a * 100:+.1f}%"


def _result_to_dict(r: pipeline.PipelineResult) -> dict:
    return {
        "variant": r.variant,
        "input_ko": r.input_ko,
        "steps": [asdict(s) for s in r.steps],
        "final_output": r.final_output,
        "intermediate_en": r.intermediate_en,
        "claude_output_en": r.claude_output_en,
        "total_input_tokens": r.total_input_tokens,
        "total_output_tokens": r.total_output_tokens,
        "total_cost_usd": r.total_cost_usd,
        "total_latency_ms": r.total_latency_ms,
    }


def load_report_from_json(path: Path) -> BenchmarkReport:
    """Reconstruct a BenchmarkReport-like object from a saved bench_*.json.

    Recomputes total_tokens and total_cost_usd from the step list using the
    current PRICING table — so updating prices in tokens.py automatically
    flows into re-rendered charts without re-running the benchmark.
    """
    from .tokens import PRICING

    def _recalc(ns: SimpleNamespace) -> None:
        ns.total_input_tokens = sum(s.input_tokens for s in ns.steps)
        ns.total_output_tokens = sum(s.output_tokens for s in ns.steps)
        ns.total_tokens = ns.total_input_tokens + ns.total_output_tokens
        cost = 0.0
        for s in ns.steps:
            # Prefer actual cost from the API (Claude Code reports total_cost_usd directly)
            actual = getattr(s, "actual_cost_usd", None)
            if actual is not None:
                cost += actual
            elif s.model in PRICING:
                in_r, out_r = PRICING[s.model]
                cost += (s.input_tokens * in_r + s.output_tokens * out_r) / 1_000_000
        ns.total_cost_usd = cost

    data = json.loads(Path(path).read_text(encoding="utf-8"))
    outcomes = []
    for o in data["outcomes"]:
        task = BenchmarkTask(**o["task"])
        a_dict = {k: v for k, v in o["a"].items() if k != "steps"}
        a = SimpleNamespace(**a_dict)
        a.steps = [SimpleNamespace(**s) for s in o["a"]["steps"]]
        _recalc(a)
        b_dict = {k: v for k, v in o["b"].items() if k != "steps"}
        b = SimpleNamespace(**b_dict)
        b.steps = [SimpleNamespace(**s) for s in o["b"]["steps"]]
        _recalc(b)
        outcomes.append(SimpleNamespace(task=task, a=a, b=b))
    report = BenchmarkReport(
        started_at=data["started_at"],
        claude_model=data["claude_model"],
        mode=data["mode"],
        outcomes=outcomes,
    )
    return report


def save_report(report: BenchmarkReport, out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    md_path = out_dir / f"bench_{stamp}.md"
    json_path = out_dir / f"bench_{stamp}.json"

    md_path.write_text(render_markdown(report), encoding="utf-8")

    json_payload = {
        "started_at": report.started_at,
        "claude_model": report.claude_model,
        "mode": report.mode,
        "outcomes": [
            {
                "task": asdict(o.task),
                "a": _result_to_dict(o.a),
                "b": _result_to_dict(o.b),
            }
            for o in report.outcomes
        ],
    }
    json_path.write_text(json.dumps(json_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return md_path, json_path
