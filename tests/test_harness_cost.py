"""Cost guard (.claude/hooks/cost_rules.py, trim_output.py, session_size.py), user rule of 2026-11-25."""
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOOKS = ROOT / ".claude" / "hooks"
sys.path.insert(0, str(HOOKS))


def _load(name):
    spec = importlib.util.spec_from_file_location(name, HOOKS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cost = _load("cost_rules")
guard = _load("guard")
session = _load("session_size")
CONSOLE = "mcp__Claude_Browser__read_console_messages"


def test_unfiltered_console_read_is_refused():
    assert guard.decide(CONSOLE, {"onlyErrors": True})
    assert guard.decide(CONSOLE, {"pattern": "Error", "limit": 50})
    assert guard.decide(CONSOLE, {"pattern": "Error", "limit": 5}) is None


def test_network_body_by_request_id_passes():
    assert guard.decide("mcp__Claude_Browser__read_network_requests", {"requestId": "7"}) is None


def test_opus_only_for_judgment_seats():
    assert guard.decide("Agent", {"subagent_type": "general-purpose", "model": "opus"})
    assert guard.decide("Agent", {"subagent_type": "implementer", "model": "opus"})
    assert guard.decide("Agent", {"subagent_type": "reviewer", "model": "opus"}) is None
    assert guard.decide("Agent", {"subagent_type": "general-purpose", "model": "sonnet"}) is None


def test_preview_refusal_says_how_long_to_wait():
    msg = cost.preview_wait_reason(40)
    assert "22 s" in msg and "Do NOT retry" in msg
    assert "ask the user" in cost.preview_wait_reason(None)


def test_long_mcp_text_is_cut_and_short_is_untouched():
    long_block = [{"type": "text", "text": "x" * 30_000}, {"type": "image", "data": "..."}]
    out = cost.trimmed(long_block)
    assert len(out[0]["text"]) < 6_000 and out[1] == long_block[1]
    assert cost.trimmed([{"type": "text", "text": "ok"}]) is None
    assert cost.trimmed("y" * 10_000).endswith("more characters]")


def test_session_note_only_for_long_transcripts():
    assert session.note_for(session.LONG_BYTES) and session.note_for(1_000) is None


def test_hooks_are_wired_in_settings():
    hooks = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))["hooks"]
    pre = hooks["PreToolUse"][0]["matcher"]
    assert "Agent" in pre and CONSOLE in pre
    assert any("trim_output.py" in h["hooks"][0]["command"] for h in hooks["PostToolUse"])
    assert "session_size.py" in hooks["UserPromptSubmit"][0]["hooks"][0]["command"]
