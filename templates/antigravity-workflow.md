---
description: Use my Claude Brain ({{BRAIN_FWD}}): save, find or update notes. Usage - /brain save <what> | find <text> | update | status
---

My Claude Brain is a folder of plain markdown at `{{BRAIN_FWD}}` (rules in its `CLAUDE.md`).
It is private to this computer: never publish or upload it. Never write secrets into it.

1. Read `{{BRAIN_FWD}}/CLAUDE.md` and `{{BRAIN_FWD}}/profile/me.md`.
2. Work out what I asked for:
   - **save <what>**: put it in `projects/<current-folder-name>.md` (project fact; create from
     `projects/_template.md` if missing), `knowledge/<topic>.md` (reusable fix),
     `decisions/YYYY-MM-DD-<topic>.md` (a decision and why) or `profile/me.md` (a preference).
     Update existing files instead of duplicating.
   - **find <text>**: search `{{BRAIN_FWD}}` (curated notes first, then `sessions/`) and answer with
     what you found and the file paths.
   - **update**: refresh `projects/<current-folder-name>.md` from this conversation.
   - **status**: run `brain status` in a terminal and summarise.
3. Tell me in one or two lines what you saved or found, with the file path.
