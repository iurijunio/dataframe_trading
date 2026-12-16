---
paths:
  - ".claude/hooks/**"
  - ".claude/agents/**"
  - "docs/superpowers/plans/**"
  - "docs/superpowers/specs/**"
---
# Cost (user's rule, 2026-11-25)

The guard (`.claude/hooks/guard.py` + `cost_rules.py`) refuses the cases it can see and says why;
this file is the reason behind each refusal.

- **Models:** implementation, fixes, tests and mutation go to the project agents (`implementer`, `tester`,
  `mutation`) on their own model. Never pass `model: opus` outside reviewer/auditor/architecture-reviewer/
  Plan/ui-designer. A fix round is a NEW cheap agent with a short brief, not a resumed agent with a long
  history (skill instructions that say "resume the implementer" yield to this). `implementer` does not
  commit: the main session commits by path.
- **Browser and logs:** read console/network/logs with `pattern` and `limit` <= 10; long MCP outputs are
  cut by `.claude/hooks/trim_output.py`.
- **Test suite:** during the work run only the touched files' tests. The whole suite runs **once, at the end**,
  and only for high-impact changes (see "Task size" in `AGENTS.md`), in the background (`tester` agent or
  `run_in_background`) with quiet output; never poll it. A fix after a red suite reruns the failed files first.
- **Blocked copy of the app:** when the guard says the capture state is fresh, wait once for the time it
  gives, then try once. Never retry in a loop.
- **Sessions:** a brainstorming/design session does not implement: once the plan is approved, each large
  task goes to its own session (`start_session`, fresh context, a complete brief), more than one if needed.
  When the guard warns that the session is long, offer the user a new session with a handoff brief (goal,
  branch, done, pending, decisions, files to read) before more work.
