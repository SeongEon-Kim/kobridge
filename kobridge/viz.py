"""Matplotlib-based charts for A vs B benchmark results (발표자료용)."""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager, rcParams

from .benchmark import BenchmarkReport
from .tokens import PRICING, PROVIDER

A_COLOR = "#DC2626"  # red — baseline
B_COLOR = "#2563EB"  # blue — KoBridge
STEP_COLORS = {
    "solar_compile": "#10B981",      # green
    "claude_call": "#2563EB",         # blue
    "solar_translate_ko": "#A78BFA",   # purple — new (literal translation)
    "solar_summarize_ko": "#A78BFA",   # purple — legacy (5-field summary)
}
PROVIDER_COLORS = {
    "Upstage": "#10B981",     # green
    "Anthropic": "#F59E0B",   # amber
}


def _step_cost(step) -> float:
    actual = getattr(step, "actual_cost_usd", None)
    if actual is not None:
        return float(actual)
    if step.model not in PRICING:
        return 0.0
    in_rate, out_rate = PRICING[step.model]
    return (step.input_tokens * in_rate + step.output_tokens * out_rate) / 1_000_000


def _recalc_total_cost(result) -> float:
    return sum(_step_cost(s) for s in result.steps)


def setup_korean_font() -> str:
    """Pick the first available Korean font on this system."""
    candidates = [
        "AppleGothic",
        "Apple SD Gothic Neo",
        "Nanum Gothic",
        "NanumGothic",
        "Noto Sans CJK KR",
        "Malgun Gothic",
        "Hiragino Maru Gothic Pro",
    ]
    available = {f.name for f in font_manager.fontManager.ttflist}
    chosen = next((c for c in candidates if c in available), None)
    if chosen:
        rcParams["font.family"] = chosen
    rcParams["axes.unicode_minus"] = False
    return chosen or "default"


def _short_label(task_id: str) -> str:
    return {
        "pdf_analysis_mvp": "PDF 분석",
        "login_feature": "로그인 기능",
        "kobridge_self_describe": "KoBridge 자기설명",
    }.get(task_id, task_id)


def chart_token_comparison(report: BenchmarkReport, out_path: Path) -> Path:
    labels = [_short_label(o.task.id) for o in report.outcomes]
    a_in = [o.a.total_input_tokens for o in report.outcomes]
    a_out = [o.a.total_output_tokens for o in report.outcomes]
    b_in = [o.b.total_input_tokens for o in report.outcomes]
    b_out = [o.b.total_output_tokens for o in report.outcomes]

    x = np.arange(len(labels))
    width = 0.35

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.bar(x - width / 2, a_in, width, label="A 입력", color=A_COLOR, alpha=0.55)
    ax.bar(x - width / 2, a_out, width, bottom=a_in, label="A 출력", color=A_COLOR)
    ax.bar(x + width / 2, b_in, width, label="B 입력 (누적)", color=B_COLOR, alpha=0.55)
    ax.bar(x + width / 2, b_out, width, bottom=b_in, label="B 출력 (누적)", color=B_COLOR)

    for i, (ai, ao, bi, bo) in enumerate(zip(a_in, a_out, b_in, b_out)):
        ax.text(i - width / 2, ai + ao + 30, f"{ai + ao:,}",
                ha="center", fontsize=9, color="#7F1D1D")
        ax.text(i + width / 2, bi + bo + 30, f"{bi + bo:,}",
                ha="center", fontsize=9, color="#1E3A8A")

    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("토큰 수")
    ax.set_title("A안 vs B안 토큰 사용량 비교 (입력+출력 누적)")
    ax.legend(loc="upper left")
    ax.grid(axis="y", alpha=0.3)

    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def chart_cost_comparison(report: BenchmarkReport, out_path: Path) -> Path:
    labels = [_short_label(o.task.id) for o in report.outcomes]
    a_cost = [o.a.total_cost_usd for o in report.outcomes]
    b_cost = [o.b.total_cost_usd for o in report.outcomes]

    x = np.arange(len(labels))
    width = 0.35

    fig, ax = plt.subplots(figsize=(10, 6))
    bars_a = ax.bar(x - width / 2, a_cost, width, label="A안 (Claude 직행)", color=A_COLOR)
    bars_b = ax.bar(x + width / 2, b_cost, width, label="B안 (KoBridge)", color=B_COLOR)

    for bar, v in list(zip(bars_a, a_cost)) + list(zip(bars_b, b_cost)):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height(),
                f"${v:.4f}", ha="center", va="bottom", fontsize=9)

    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("비용 (USD, 추정치)")
    ax.set_title("A안 vs B안 호출 비용 비교")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)

    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def chart_latency_comparison(report: BenchmarkReport, out_path: Path) -> Path:
    labels = [_short_label(o.task.id) for o in report.outcomes]
    a_lat = [o.a.total_latency_ms / 1000 for o in report.outcomes]
    b_lat = [o.b.total_latency_ms / 1000 for o in report.outcomes]

    x = np.arange(len(labels))
    width = 0.35

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.bar(x - width / 2, a_lat, width, label="A안", color=A_COLOR)
    ax.bar(x + width / 2, b_lat, width, label="B안", color=B_COLOR)

    for i, (a, b) in enumerate(zip(a_lat, b_lat)):
        ax.text(i - width / 2, a, f"{a:.1f}s", ha="center", va="bottom", fontsize=9)
        ax.text(i + width / 2, b, f"{b:.1f}s", ha="center", va="bottom", fontsize=9)

    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("Latency (초)")
    ax.set_title("A안 vs B안 응답 시간 비교")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)

    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def chart_b_pipeline_breakdown(report: BenchmarkReport, out_path: Path) -> Path:
    """B 파이프라인의 3단계가 어떻게 누적되는지 stacked bar."""
    labels = [_short_label(o.task.id) for o in report.outcomes]
    step_names = ["solar_compile", "claude_call", "solar_translate_ko"]
    pretty = {
        "solar_compile": "Solar 번역 (KO→EN)",
        "claude_call": "Claude Code 호출",
        "solar_translate_ko": "Solar 번역 (EN→KO)",
        "solar_summarize_ko": "Solar 요약 (EN→KO, legacy)",
    }

    # tokens per step per task. Accept both new (translate) and legacy (summarize) step names.
    data = {sn: [] for sn in step_names}
    for o in report.outcomes:
        by_name = {s.name: s for s in o.b.steps}
        for sn in step_names:
            s = by_name.get(sn)
            if s is None and sn == "solar_translate_ko":
                s = by_name.get("solar_summarize_ko")  # legacy fallback
            data[sn].append((s.input_tokens + s.output_tokens) if s else 0)

    x = np.arange(len(labels))
    width = 0.5

    fig, ax = plt.subplots(figsize=(10, 6))
    bottom = np.zeros(len(labels))
    for sn in step_names:
        vals = np.array(data[sn])
        ax.bar(x, vals, width, bottom=bottom, label=pretty[sn], color=STEP_COLORS[sn])
        for i, v in enumerate(vals):
            if v > 0:
                ax.text(i, bottom[i] + v / 2, f"{int(v):,}",
                        ha="center", va="center", fontsize=9, color="white")
        bottom += vals

    for i, total in enumerate(bottom):
        ax.text(i, total + 30, f"총 {int(total):,}",
                ha="center", va="bottom", fontsize=10, fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("토큰 수 (입력+출력)")
    ax.set_title("B 파이프라인 단계별 토큰 분해")
    ax.legend(loc="upper left")
    ax.grid(axis="y", alpha=0.3)

    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def chart_summary_dashboard(report: BenchmarkReport, out_path: Path) -> Path:
    """단일 PNG로 4 차트를 묶은 발표용 대시보드."""
    labels = [_short_label(o.task.id) for o in report.outcomes]
    x = np.arange(len(labels))
    width = 0.35

    fig, axes = plt.subplots(2, 2, figsize=(15, 10))

    # 1. Tokens
    ax = axes[0, 0]
    a_tot = [o.a.total_tokens for o in report.outcomes]
    b_tot = [o.b.total_tokens for o in report.outcomes]
    ax.bar(x - width / 2, a_tot, width, label="A안", color=A_COLOR)
    ax.bar(x + width / 2, b_tot, width, label="B안", color=B_COLOR)
    for i, (a, b) in enumerate(zip(a_tot, b_tot)):
        ax.text(i - width / 2, a, f"{a:,}", ha="center", va="bottom", fontsize=8)
        ax.text(i + width / 2, b, f"{b:,}", ha="center", va="bottom", fontsize=8)
    ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=9)
    ax.set_title("총 토큰 사용량")
    ax.set_ylabel("토큰"); ax.legend(); ax.grid(axis="y", alpha=0.3)

    # 2. Cost
    ax = axes[0, 1]
    a_cost = [o.a.total_cost_usd for o in report.outcomes]
    b_cost = [o.b.total_cost_usd for o in report.outcomes]
    ax.bar(x - width / 2, a_cost, width, label="A안", color=A_COLOR)
    ax.bar(x + width / 2, b_cost, width, label="B안", color=B_COLOR)
    for i, (a, b) in enumerate(zip(a_cost, b_cost)):
        ax.text(i - width / 2, a, f"${a:.4f}", ha="center", va="bottom", fontsize=8)
        ax.text(i + width / 2, b, f"${b:.4f}", ha="center", va="bottom", fontsize=8)
    ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=9)
    ax.set_title("호출 비용 (USD, 추정)")
    ax.set_ylabel("USD"); ax.legend(); ax.grid(axis="y", alpha=0.3)

    # 3. Latency
    ax = axes[1, 0]
    a_lat = [o.a.total_latency_ms / 1000 for o in report.outcomes]
    b_lat = [o.b.total_latency_ms / 1000 for o in report.outcomes]
    ax.bar(x - width / 2, a_lat, width, label="A안", color=A_COLOR)
    ax.bar(x + width / 2, b_lat, width, label="B안", color=B_COLOR)
    for i, (a, b) in enumerate(zip(a_lat, b_lat)):
        ax.text(i - width / 2, a, f"{a:.1f}s", ha="center", va="bottom", fontsize=8)
        ax.text(i + width / 2, b, f"{b:.1f}s", ha="center", va="bottom", fontsize=8)
    ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=9)
    ax.set_title("응답 시간 (초)")
    ax.set_ylabel("초"); ax.legend(); ax.grid(axis="y", alpha=0.3)

    # 4. Output structure (length comparison)
    ax = axes[1, 1]
    a_out_len = [len(o.a.final_output) for o in report.outcomes]
    b_out_len = [len(o.b.final_output) for o in report.outcomes]
    ax.bar(x - width / 2, a_out_len, width, label="A안 최종 출력", color=A_COLOR)
    ax.bar(x + width / 2, b_out_len, width, label="B안 최종 출력 (한국어 요약)", color=B_COLOR)
    for i, (a, b) in enumerate(zip(a_out_len, b_out_len)):
        ax.text(i - width / 2, a, f"{a:,}", ha="center", va="bottom", fontsize=8)
        ax.text(i + width / 2, b, f"{b:,}", ha="center", va="bottom", fontsize=8)
    ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=9)
    ax.set_title("최종 출력 길이 (문자 수)")
    ax.set_ylabel("문자 수"); ax.legend(); ax.grid(axis="y", alpha=0.3)

    fig.suptitle(
        f"KoBridge 벤치마크 — A안(한국어→Claude) vs B안(KoBridge)   "
        f"[Claude: {report.claude_model}, Mode: {report.mode}]",
        fontsize=13,
        fontweight="bold",
    )
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def chart_step_breakdown_all(report: BenchmarkReport, out_path: Path) -> Path:
    """각 step별로 input/output 토큰을 나란히 — A의 1단계 + B의 3단계를 한 화면에."""
    setup_korean_font()
    n_tasks = len(report.outcomes)
    fig, axes = plt.subplots(1, n_tasks, figsize=(6 * n_tasks, 6), sharey=False)
    if n_tasks == 1:
        axes = [axes]

    for ax, o in zip(axes, report.outcomes):
        # Build per-step in/out across A and B
        rows = []  # (step_label, model, in_tok, out_tok)
        rows.append(("[A] Claude", o.a.steps[0].model, o.a.steps[0].input_tokens, o.a.steps[0].output_tokens))
        b_by = {s.name: s for s in o.b.steps}
        rows.append(("[B] Solar 변환\n(KO→EN)", "solar-pro2",
                     b_by["solar_compile"].input_tokens, b_by["solar_compile"].output_tokens))
        rows.append(("[B] Claude\n(영어 spec)", b_by["claude_call"].model,
                     b_by["claude_call"].input_tokens, b_by["claude_call"].output_tokens))
        ko_step = b_by.get("solar_translate_ko") or b_by.get("solar_summarize_ko")
        rows.append(("[B] Solar 번역\n(EN→KO)", "solar-pro2",
                     ko_step.input_tokens, ko_step.output_tokens))

        labels = [r[0] for r in rows]
        ins = [r[2] for r in rows]
        outs = [r[3] for r in rows]
        colors = [PROVIDER_COLORS[PROVIDER.get(r[1], "Anthropic")] for r in rows]

        x = np.arange(len(labels))
        ax.bar(x, ins, color=colors, alpha=0.5, label="입력")
        ax.bar(x, outs, bottom=ins, color=colors, label="출력")
        for i, (in_, out_) in enumerate(zip(ins, outs)):
            ax.text(i, in_ / 2, f"in\n{in_:,}", ha="center", va="center", fontsize=8, color="black")
            ax.text(i, in_ + out_ / 2, f"out\n{out_:,}", ha="center", va="center", fontsize=8, color="white")
            ax.text(i, in_ + out_ + 200, f"총 {in_+out_:,}", ha="center", va="bottom",
                    fontsize=9, fontweight="bold")
        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=9)
        ax.set_ylabel("토큰 수")
        ax.set_title(_short_label(o.task.id))
        ax.grid(axis="y", alpha=0.3)

    # Legend explaining provider colors (only once)
    from matplotlib.patches import Patch
    handles = [Patch(facecolor=PROVIDER_COLORS["Upstage"], label="Upstage (Solar)"),
               Patch(facecolor=PROVIDER_COLORS["Anthropic"], label="Anthropic (Claude)")]
    fig.legend(handles=handles, loc="upper center", ncol=2, fontsize=11,
               bbox_to_anchor=(0.5, 1.02))
    fig.suptitle("단계별 토큰 분해 — A안(1 step) vs B안(3 steps)",
                 fontsize=14, fontweight="bold", y=1.05)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out_path


def chart_cost_by_provider(report: BenchmarkReport, out_path: Path) -> Path:
    """Anthropic 비용 vs Upstage 비용을 분리해서 stacked bar."""
    setup_korean_font()
    labels = [_short_label(o.task.id) for o in report.outcomes]

    # For A: only Anthropic
    a_anth = [_step_cost(o.a.steps[0]) for o in report.outcomes]
    a_ups = [0.0 for _ in report.outcomes]

    # For B: split steps by provider
    b_anth = []
    b_ups = []
    for o in report.outcomes:
        anth, ups = 0.0, 0.0
        for s in o.b.steps:
            c = _step_cost(s)
            if PROVIDER.get(s.model) == "Anthropic":
                anth += c
            else:
                ups += c
        b_anth.append(anth)
        b_ups.append(ups)

    x = np.arange(len(labels))
    width = 0.35

    fig, ax = plt.subplots(figsize=(11, 6.5))
    ax.bar(x - width / 2, a_anth, width, color=PROVIDER_COLORS["Anthropic"], label="Anthropic (Claude)")
    ax.bar(x - width / 2, a_ups, width, bottom=a_anth, color=PROVIDER_COLORS["Upstage"], label="Upstage (Solar)")
    ax.bar(x + width / 2, b_anth, width, color=PROVIDER_COLORS["Anthropic"])
    ax.bar(x + width / 2, b_ups, width, bottom=b_anth, color=PROVIDER_COLORS["Upstage"])

    for i in range(len(labels)):
        ax.text(i - width / 2, a_anth[i] + a_ups[i], f"A\n${a_anth[i]+a_ups[i]:.4f}",
                ha="center", va="bottom", fontsize=9, fontweight="bold")
        ax.text(i + width / 2, b_anth[i] + b_ups[i], f"B\n${b_anth[i]+b_ups[i]:.4f}",
                ha="center", va="bottom", fontsize=9, fontweight="bold")
        # Inside Anthropic portion of B
        if b_anth[i] > 0:
            ax.text(i + width / 2, b_anth[i] / 2, f"${b_anth[i]:.4f}",
                    ha="center", va="center", fontsize=8, color="white")
        if b_ups[i] > 0:
            ax.text(i + width / 2, b_anth[i] + b_ups[i] / 2, f"${b_ups[i]:.4f}",
                    ha="center", va="center", fontsize=8, color="white")

    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("비용 (USD)")
    ax.set_title("Provider별 비용 분해 — A안 vs B안 (Upstage Solar는 ~10x 저렴)")
    ax.legend(loc="upper left")
    ax.grid(axis="y", alpha=0.3)

    # Annotate Anthropic-only delta below x-axis
    delta_anth = []
    for a, b in zip(a_anth, b_anth):
        if a > 0:
            delta_anth.append(f"Δ Anthropic만: {(b-a)/a*100:+.1f}%")
        else:
            delta_anth.append("")
    for i, txt in enumerate(delta_anth):
        ax.text(i, -max(b_anth+b_ups+a_anth)*0.06, txt, ha="center", va="top", fontsize=9,
                color="#7C2D12", fontweight="bold")

    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def chart_anthropic_only(report: BenchmarkReport, out_path: Path) -> Path:
    """Anthropic 비용·토큰만 비교 — '사용자가 짚은 view'."""
    setup_korean_font()
    labels = [_short_label(o.task.id) for o in report.outcomes]

    a_in = [o.a.steps[0].input_tokens for o in report.outcomes]
    a_out = [o.a.steps[0].output_tokens for o in report.outcomes]
    b_in, b_out = [], []
    for o in report.outcomes:
        cs = next((s for s in o.b.steps if s.name == "claude_call"), None)
        b_in.append(cs.input_tokens if cs else 0)
        b_out.append(cs.output_tokens if cs else 0)

    x = np.arange(len(labels))
    width = 0.35

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 6))

    # Left: tokens
    ax1.bar(x - width / 2, a_in, width, color=A_COLOR, alpha=0.55, label="A 입력")
    ax1.bar(x - width / 2, a_out, width, bottom=a_in, color=A_COLOR, label="A 출력")
    ax1.bar(x + width / 2, b_in, width, color=B_COLOR, alpha=0.55, label="B 입력")
    ax1.bar(x + width / 2, b_out, width, bottom=b_in, color=B_COLOR, label="B 출력")
    for i in range(len(labels)):
        ax1.text(i - width / 2, a_in[i] + a_out[i] + 200, f"{a_in[i]+a_out[i]:,}",
                 ha="center", va="bottom", fontsize=9)
        ax1.text(i + width / 2, b_in[i] + b_out[i] + 200, f"{b_in[i]+b_out[i]:,}",
                 ha="center", va="bottom", fontsize=9)
        ax1.text(i - width / 2, a_in[i] / 2, f"in {a_in[i]}", ha="center", va="center", fontsize=8)
        ax1.text(i + width / 2, b_in[i] / 2, f"in {b_in[i]}", ha="center", va="center", fontsize=8)
    ax1.set_xticks(x); ax1.set_xticklabels(labels)
    ax1.set_ylabel("Claude 토큰 (입+출)")
    ax1.set_title("Anthropic (Claude) 토큰만 비교")
    ax1.legend(); ax1.grid(axis="y", alpha=0.3)

    # Right: cost
    a_cost = [_step_cost(o.a.steps[0]) for o in report.outcomes]
    b_cost = []
    for o in report.outcomes:
        cs = next((s for s in o.b.steps if s.name == "claude_call"), None)
        b_cost.append(_step_cost(cs) if cs else 0.0)
    ax2.bar(x - width / 2, a_cost, width, color=A_COLOR, label="A안")
    ax2.bar(x + width / 2, b_cost, width, color=B_COLOR, label="B안")
    for i, (a, b) in enumerate(zip(a_cost, b_cost)):
        ax2.text(i - width / 2, a, f"${a:.4f}", ha="center", va="bottom", fontsize=9)
        ax2.text(i + width / 2, b, f"${b:.4f}", ha="center", va="bottom", fontsize=9)
        if a > 0:
            ax2.text(i, max(a, b) * 1.12, f"Δ {(b-a)/a*100:+.1f}%",
                     ha="center", va="bottom", fontsize=10, fontweight="bold",
                     color="#7C2D12")
    ax2.set_xticks(x); ax2.set_xticklabels(labels)
    ax2.set_ylabel("Claude 비용 (USD)")
    ax2.set_title("Anthropic (Claude) 비용만 비교")
    ax2.legend(); ax2.grid(axis="y", alpha=0.3)

    fig.suptitle("사용자가 짚은 view: Anthropic 호출만 비교 (Solar 전·후처리 제외)",
                 fontsize=13, fontweight="bold")
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def generate_all(report: BenchmarkReport, out_dir: Path, prefix: str = "chart") -> list[Path]:
    setup_korean_font()
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = [
        chart_summary_dashboard(report, out_dir / f"{prefix}_dashboard.png"),
        chart_token_comparison(report, out_dir / f"{prefix}_tokens.png"),
        chart_cost_comparison(report, out_dir / f"{prefix}_cost.png"),
        chart_latency_comparison(report, out_dir / f"{prefix}_latency.png"),
        chart_b_pipeline_breakdown(report, out_dir / f"{prefix}_b_breakdown.png"),
        chart_step_breakdown_all(report, out_dir / f"{prefix}_step_breakdown.png"),
        chart_cost_by_provider(report, out_dir / f"{prefix}_cost_by_provider.png"),
        chart_anthropic_only(report, out_dir / f"{prefix}_anthropic_only.png"),
    ]
    return paths
