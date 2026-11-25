"""PostToolUse: cut long browser/MCP outputs before they enter the conversation.

Every later turn re-reads the conversation, so one 30k-character console dump is paid many times
(2026-11-25). Any error lets the output through unchanged.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cost_rules  # noqa: E402  (sibling module, path set above)


def main() -> None:
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
        if not str(data.get("tool_name", "")).startswith("mcp__"):
            return
        new = cost_rules.trimmed(data.get("tool_response"))
    except Exception:  # swallow: trimming is an economy, never a reason to break the tool
        return
    if new is not None:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse",
                                                 "updatedMCPToolOutput": new}}))


if __name__ == "__main__":
    main()
