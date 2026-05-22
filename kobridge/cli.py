"""KoBridge CLI: compile / summarize / pipeline / bench."""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from . import benchmark, compiler, pipeline, summarizer
from .tasks import IDEA_MD_TASKS


def _read_text(arg_value: str | None, file_path: str | None, name: str) -> str:
    if file_path:
        return Path(file_path).read_text(encoding="utf-8")
    if arg_value:
        return arg_value
    raise SystemExit(f"error: provide {name} as positional arg or --file")


def cmd_compile(args: argparse.Namespace) -> int:
    text = _read_text(args.text, args.file, "Korean text")
    result = compiler.compile(text, mode=args.mode, reasoning_effort=args.effort)
    if args.json:
        print(json.dumps(asdict(result), ensure_ascii=False, indent=2))
    else:
        print(result.output_en)
        print(
            f"\n--- usage: in={result.prompt_tokens} out={result.completion_tokens} "
            f"total={result.total_tokens} effort={result.reasoning_effort} "
            f"korean_leak={result.has_korean_leak}",
            file=sys.stderr,
        )
    return 0


def cmd_summarize(args: argparse.Namespace) -> int:
    text = _read_text(args.text, args.file, "English text")
    result = summarizer.summarize_ko(text, reasoning_effort=args.effort)
    if args.json:
        print(json.dumps(asdict(result), ensure_ascii=False, indent=2))
    else:
        print(result.output_ko)
        print(
            f"\n--- usage: in={result.prompt_tokens} out={result.completion_tokens} "
            f"total={result.total_tokens}",
            file=sys.stderr,
        )
    return 0


def cmd_pipeline(args: argparse.Namespace) -> int:
    text = _read_text(args.text, args.file, "Korean text")
    a = pipeline.run_baseline_a(text, claude_model=args.claude_model)
    b = pipeline.run_kobridge_b(text, mode=args.mode, claude_model=args.claude_model)

    print("=" * 70)
    print("A안: 한국어 → Claude 직행")
    print("=" * 70)
    print(a.final_output)
    print()
    print(
        f"[A] tokens in={a.total_input_tokens} out={a.total_output_tokens} "
        f"cost=${a.total_cost_usd:.4f} latency={a.total_latency_ms}ms"
    )
    print()
    print("=" * 70)
    print("B안: KoBridge (Solar → Claude → Solar 요약)")
    print("=" * 70)
    print(b.final_output)
    print()
    for s in b.steps:
        print(
            f"  - {s.name} ({s.model}): in={s.input_tokens} out={s.output_tokens} "
            f"{s.latency_ms}ms"
        )
    print(
        f"[B] tokens in={b.total_input_tokens} out={b.total_output_tokens} "
        f"cost=${b.total_cost_usd:.4f} latency={b.total_latency_ms}ms"
    )
    print()
    if a.total_tokens:
        delta = (b.total_tokens - a.total_tokens) / a.total_tokens * 100
        print(f"토큰 변화 (B vs A): {delta:+.1f}%")
    if a.total_cost_usd:
        cost_delta = (b.total_cost_usd - a.total_cost_usd) / a.total_cost_usd * 100
        print(f"비용 변화 (B vs A): {cost_delta:+.1f}%")
    return 0


def cmd_bench(args: argparse.Namespace) -> int:
    report = benchmark.run_benchmark(
        IDEA_MD_TASKS,
        claude_model=args.claude_model,
        mode=args.mode,
    )
    out_dir = Path(args.out)
    md_path, json_path = benchmark.save_report(report, out_dir)
    print(f"Benchmark complete.")
    print(f"  - Markdown: {md_path}")
    print(f"  - JSON:     {json_path}")
    if args.viz:
        from . import viz
        chart_paths = viz.generate_all(report, out_dir, prefix=json_path.stem)
        print(f"  - Charts:")
        for p in chart_paths:
            print(f"      {p}")
    print()
    print(benchmark.render_markdown(report).split("\n\n## ")[0])  # summary table only
    return 0


def cmd_viz(args: argparse.Namespace) -> int:
    from . import viz
    json_path = Path(args.json_file)
    report = benchmark.load_report_from_json(json_path)
    out_dir = Path(args.out) if args.out else json_path.parent
    chart_paths = viz.generate_all(report, out_dir, prefix=json_path.stem)
    print(f"Generated {len(chart_paths)} charts:")
    for p in chart_paths:
        print(f"  {p}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="kobridge", description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    # compile
    p_compile = sub.add_parser("compile", help="Korean -> English (single call)")
    p_compile.add_argument("text", nargs="?", help="Korean input text")
    p_compile.add_argument("--file", help="Read Korean text from file")
    p_compile.add_argument(
        "--mode",
        choices=[m.value for m in compiler.Mode],
        default=compiler.Mode.TRANSLATION.value,
    )
    p_compile.add_argument("--effort", choices=["low", "high"], default=None)
    p_compile.add_argument("--json", action="store_true")
    p_compile.set_defaults(func=cmd_compile)

    # summarize
    p_sum = sub.add_parser("summarize", help="English -> Korean structured summary")
    p_sum.add_argument("text", nargs="?")
    p_sum.add_argument("--file")
    p_sum.add_argument("--effort", choices=["low", "high"], default="low")
    p_sum.add_argument("--json", action="store_true")
    p_sum.set_defaults(func=cmd_summarize)

    # pipeline (single task A+B)
    p_pipe = sub.add_parser("pipeline", help="Run both A and B for one Korean input")
    p_pipe.add_argument("text", nargs="?")
    p_pipe.add_argument("--file")
    p_pipe.add_argument(
        "--mode",
        choices=[m.value for m in compiler.Mode],
        default=compiler.Mode.TRANSLATION.value,
    )
    p_pipe.add_argument("--claude-model", default=None)
    p_pipe.set_defaults(func=cmd_pipeline)

    # bench (all idea.md tasks)
    p_bench = sub.add_parser("bench", help="Run benchmark over idea.md example tasks")
    p_bench.add_argument(
        "--mode",
        choices=[m.value for m in compiler.Mode],
        default=compiler.Mode.TRANSLATION.value,
    )
    p_bench.add_argument("--claude-model", default=None)
    p_bench.add_argument("--out", default="results")
    p_bench.add_argument("--viz", action="store_true", help="Also emit PNG charts")
    p_bench.set_defaults(func=cmd_bench)

    # viz (re-render charts from an existing bench JSON)
    p_viz = sub.add_parser("viz", help="Render charts from a saved bench_*.json")
    p_viz.add_argument("json_file", help="Path to bench_*.json from a previous run")
    p_viz.add_argument("--out", default=None, help="Output dir (default: alongside JSON)")
    p_viz.set_defaults(func=cmd_viz)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
