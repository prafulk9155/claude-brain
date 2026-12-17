## Claude Brain (shared permanent memory)
My brain is a folder of plain markdown at `{{BRAIN_FWD}}`. It is shared by every AI tool I use
(Claude Code, Antigravity, Gemini CLI, Codex, ...), so nothing is lost when I switch tools or models.
Read `{{BRAIN_FWD}}/CLAUDE.md` once for the full rules.

At the start of work in a project:
- Read `{{BRAIN_FWD}}/profile/me.md` (who I am, standing preferences).
- Read `{{BRAIN_FWD}}/projects/<current-folder-name>.md` if it exists.
- When past work, decisions or paths could matter, search the brain (`SESSIONS.md`, `PROJECTS-INDEX.md`,
  `knowledge/`, `decisions/`) before asking me or starting from scratch.

At the end of meaningful work, save what lasts (this tool has no auto-save hook, so do it by hand):
- Project facts (paths, stack, deploy, gotchas, what is done / open) -> `{{BRAIN_FWD}}/projects/<folder-name>.md`
  (copy `projects/_template.md` if it is missing).
- Reusable fixes or how-tos -> `knowledge/<topic>.md`. Important decisions -> `decisions/YYYY-MM-DD-<topic>.md`.
- New standing preferences -> `profile/me.md`.
- Update an existing note instead of creating a duplicate. Use absolute dates. Keep notes short and factual.
- **Never store secrets** (passwords, API keys, tokens). Write "key is in the env / vault" instead.

Never hand-edit the auto-generated files (`SESSIONS.md`, `PROJECTS-INDEX.md`, `sessions/`, `memory-mirror/`,
`config-backup/`, `brain-dashboard.html`). The brain is private to this computer: never publish or upload it.
