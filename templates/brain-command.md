---
description: "Use my Claude Brain ({{BRAIN_FWD}}): /brain save <what> · /brain find <text> · /brain update · /brain status"
argument-hint: "save <what> | find <text> | update | status | report [period] | sort-inbox"
---

My Claude Brain is at `{{BRAIN_FWD}}` (rules in its `CLAUDE.md`). It is private and
local to this computer: never publish, upload or share any of it.

Request: $ARGUMENTS

Do what the request asks:
- **save <what>** (or any plain text): save it in the right place. A project-specific fact goes in
  `projects/<current-project-folder-name>.md` (create it from `projects/_template.md` if missing),
  a reusable fix or how-to in `knowledge/<topic>.md`, a decision with its reasons in
  `decisions/YYYY-MM-DD-<topic>.md`, a personal preference in `profile/me.md`. If it refers to
  "this" or "what we did", summarise the relevant part of this conversation. Update existing
  files rather than duplicating. No secrets.
- **find <text>**: search the brain (Grep over `{{BRAIN_FWD}}`, curated notes first, then
  `sessions/`) and answer with what you found and the file paths.
- **update**: refresh `projects/<current-project-folder-name>.md` from this conversation and the
  recent sessions for this project in `PROJECTS-INDEX.md`: paths, stack, run, deploy, gotchas,
  done, open.
- **status**: run `brain status` and summarise.
- **report [period]** (today, yesterday, week, lastweek, month, 7d, a date or `2026-12-01..2026-12-11`;
  default week): run `python {{BRAIN_FWD}}/tools/brain_report.py <period>` (`python3` on macOS / Linux) (add `--scope office` or
  `--scope personal` if I ask), read the saved file, and give me a short stand-up in plain words grouped
  by ticket, plus the timesheet totals per day. Point out sessions whose outcome says something is
  unfinished, not committed or not verified.
- **sort-inbox**: move each item in `inbox/*.md` into the right note, then mark it as filed.
- Empty request: show these options.

Then tell me in one or two lines what you saved or found, with the file path.
