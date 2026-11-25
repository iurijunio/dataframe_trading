"""Cost rules for the guard: what blew the token budget on 2026-11-25 (portfolio v2 session).

Each rule is a pure function so tests can call it without a hook run.
- Browser reads without a filter dumped the app's whole id list three times (~25k tokens).
- Retrying preview_start while the capture state file was fresh cost one full-context turn per try.
- Implementers and fix rounds ran on opus and resumed agents with ~240k tokens of history.
"""
from __future__ import annotations

BROWSER_READS = {
    "mcp__Claude_Browser__read_console_messages",
    "mcp__Claude_Browser__read_network_requests",
    "mcp__Claude_Browser__preview_logs",
    "mcp__claude-in-chrome__read_console_messages",
    "mcp__claude-in-chrome__read_network_requests",
}
MAX_ENTRIES = 10
TRIM_CHARS = 4000
STATE_FRESH_SECONDS = 60
# opus is for judgment seats (reviews, audits, design); everything else runs on its own frontmatter model
OPUS_SEATS = {"reviewer", "auditor", "architecture-reviewer", "Plan", "ui-designer"}
UNFILTERED = (f"Unfiltered browser read: pass `pattern` (or `search` for logs) and `limit` <= {MAX_ENTRIES}. "
              "Dash errors repeat the whole id list in every message.")


def browser_read_reason(tool: str, tool_input: dict) -> str | None:
    """Refuse console/network/log reads that have no filter or no small limit."""
    if tool not in BROWSER_READS or tool_input.get("requestId"):
        return None
    has_filter = any(tool_input.get(k) for k in ("pattern", "urlPattern", "search"))
    limit = tool_input.get("limit") or tool_input.get("lines")
    if not has_filter or not isinstance(limit, int) or limit > MAX_ENTRIES:
        return UNFILTERED
    return None


def preview_wait_reason(state_age: float | None) -> str:
    """Refusal for preview_start that says how long to wait, so the agent waits once instead of retrying."""
    if state_age is None or state_age >= STATE_FRESH_SECONDS:
        return ("The real app is listening on port 8050: ask the user to close it, then wait for their "
                "answer. Do not retry in a loop.")
    wait = int(STATE_FRESH_SECONDS - state_age) + 2
    return (f"The capture state file was written {int(state_age)} s ago; if the capture is closed it frees "
            f"in about {wait} s. Do NOT retry now: wait once ({wait} s, a single sleep/Monitor), then call "
            "preview_start one time. If it is still refused, the capture is running — tell the user.")


def agent_reason(tool_input: dict) -> str | None:
    """Refuse opus for seats that are not judgment work; implementation and fixes run on cheaper models."""
    model = str(tool_input.get("model") or "").lower()
    kind = tool_input.get("subagent_type") or "general-purpose"
    if model == "opus" and kind not in OPUS_SEATS:
        return (f"opus is reserved for {sorted(OPUS_SEATS)}. Implementation, fixes, tests and mutation use the "
                "project agents (implementer/tester/mutation) on their own model, or model sonnet/haiku. "
                "A small fix goes to a NEW sonnet agent with a short brief, not to a resumed long agent.")
    return None


def trimmed(response, limit: int = TRIM_CHARS):
    """Shorten an MCP tool response's text to `limit` characters; None when nothing needs trimming."""
    if isinstance(response, str):
        return _cut(response, limit) if len(response) > limit else None
    if isinstance(response, list) and response and all(isinstance(b, dict) for b in response):
        texts = [b for b in response if b.get("type") == "text"]
        if sum(len(b.get("text", "")) for b in texts) <= limit:
            return None
        share = max(limit // max(len(texts), 1), 500)
        return [dict(b, text=_cut(b["text"], share)) if b in texts else b for b in response]
    return None


def _cut(text: str, limit: int) -> str:
    return text[:limit] + f"\n[... cut by the cost guard: {len(text) - limit} more characters]"
