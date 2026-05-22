"""Claude Code (CLI) client — uses the user's claude.ai subscription via `claude -p`.

Returns a response object that mimics anthropic.Message shape so pipeline.py
doesn't need to know which backend was used.
"""
from __future__ import annotations

import json
import subprocess
import tempfile
from types import SimpleNamespace

DEFAULT_MODEL = "claude-sonnet-4-6"

# Flags chosen to keep the harness "clean" so each call is comparable:
# - --tools "": no tool use (pure text response, no Bash/Read/Write)
# - --disable-slash-commands: no skills
# - --no-session-persistence: each call is independent
# - --output-format json: structured response with usage and cost
# Not used:
# - --bare: would require ANTHROPIC_API_KEY (defeats the purpose of using the subscription)
_BASE_ARGS = [
    "claude", "-p",
    "--tools", "",
    "--disable-slash-commands",
    "--no-session-persistence",
    "--output-format", "json",
]


def call(prompt: str, *, model: str | None = None, max_tokens: int | None = None,
         timeout: float = 900.0) -> SimpleNamespace:
    """Call `claude -p` and return a normalized response.

    `max_tokens` is accepted for API compatibility but ignored — Claude Code
    doesn't expose a per-call max_tokens flag; output is bounded by the model.
    """
    args = list(_BASE_ARGS) + ["--model", model or DEFAULT_MODEL, prompt]

    # Use a fresh temp dir as cwd so Claude Code doesn't pick up project context
    # (CLAUDE.md, .claude/, MCP configs, etc.) from wherever the script was run.
    with tempfile.TemporaryDirectory(prefix="kobridge_cc_") as tmp:
        proc = subprocess.run(
            args, cwd=tmp,
            capture_output=True, text=True, timeout=timeout,
        )

    if proc.returncode != 0:
        raise RuntimeError(
            f"claude -p failed (exit {proc.returncode})\n"
            f"  stdout: {proc.stdout[:800]}\n"
            f"  stderr: {proc.stderr[:800]}"
        )

    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError as e:
        raise RuntimeError(f"claude -p returned non-JSON: {proc.stdout[:300]}") from e

    if data.get("is_error"):
        msg = str(data.get("result", "unknown"))
        api_status = data.get("api_error_status")
        if "Credit balance is too low" in msg or api_status == 400:
            raise RuntimeError(
                f"Claude Code subscription credit exhausted: {msg}\n"
                f"  Wait for the rate-limit window to reset (typically 5 hours for Pro),"
                f" or top up at https://console.anthropic.com."
            )
        raise RuntimeError(f"claude -p error (api_status={api_status}): {msg}")

    usage = data.get("usage", {})
    # Treat all "input-side" tokens (direct + cache create + cache read) as input_tokens
    in_total = (
        usage.get("input_tokens", 0)
        + usage.get("cache_creation_input_tokens", 0)
        + usage.get("cache_read_input_tokens", 0)
    )

    return SimpleNamespace(
        content=[SimpleNamespace(type="text", text=data.get("result", ""))],
        usage=SimpleNamespace(
            input_tokens=in_total,
            output_tokens=usage.get("output_tokens", 0),
            # Keep raw fields for charts that want to break down cache vs direct
            raw_input_tokens=usage.get("input_tokens", 0),
            cache_creation_input_tokens=usage.get("cache_creation_input_tokens", 0),
            cache_read_input_tokens=usage.get("cache_read_input_tokens", 0),
        ),
        actual_cost_usd=float(data.get("total_cost_usd", 0.0)),
        raw_json=data,
    )
