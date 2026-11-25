"""UserPromptSubmit: when the session transcript is large, tell the agent to offer a handoff.

A long session re-reads its whole history on every tool call; the portfolio v2 session spent 19 % of a
daily limit after its last user message mostly on that (2026-11-25). Any error adds nothing.
"""
import json
import sys
from pathlib import Path

LONG_BYTES = 8_000_000
NOTE = ("This session's transcript is {mb:.0f} MB: every tool call now re-reads it. Before new work, offer the "
        "user to continue in a NEW session (start_session, context fresh) with a handoff brief: goal, branch, "
        "what is done, what is pending, decisions taken, files and docs to read. Small answers may stay here.")


def note_for(size: int) -> str | None:
    return NOTE.format(mb=size / 1e6) if size >= LONG_BYTES else None


def main() -> None:
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
        note = note_for(Path(data.get("transcript_path", "")).stat().st_size)
    except Exception:  # swallow: a missing transcript just means no advice
        return
    if note:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
                                                 "additionalContext": note}}))


if __name__ == "__main__":
    main()
