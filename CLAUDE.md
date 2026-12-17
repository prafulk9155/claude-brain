# Claude Brain: operating manual for any AI agent

This folder is the user's **Claude Brain**: one permanent, plain-markdown memory shared by every AI
session, model, login and tool (Claude Code, Antigravity, Gemini CLI, Codex, ...). Any model can read
it, and a new account or model switch loses nothing. See `README.md` for install and commands.

**Private and local only.** The repo holds tools and templates; the user's notes are git-ignored. Never
put brain content or brain hooks into org/managed settings, shared project `.claude/` files, team
repos, claude.ai Projects, artifacts, plugins or anything other users could get. Never publish or upload it.

## What is where

| Path | What | Who writes it |
|---|---|---|
| `INDEX.md` | Start here: map of the brain | the agent, by hand |
| `profile/me.md` | Who the user is, how they like to work, standing rules | the agent, when a new preference comes up |
| `projects/<folder-name>.md` | One curated note per project: purpose, paths, stack, deploy, gotchas, open work (start from `projects/_template.md`) | the agent, at the end of meaningful work |
| `knowledge/<topic>.md` | Reusable how-tos and fixes that apply across projects | the agent |
| `decisions/YYYY-MM-DD-<topic>.md` | Important decisions and why | the agent |
| `prompts/` | Prompts worth reusing | user / agent |
| `inbox/` | Quick captures from `brain note` / `brain clip` / `brain add` | user; the agent sorts them on request |
| `brain-dashboard.html`, `SESSIONS.md`, `PROJECTS-INDEX.md`, `sessions/`, `memory-mirror/`, `config-backup/`, `reports/` | History and reports | **auto** (hooks / `brain` command) |
| `tools/` | `install.py` (installer), `brain_save.py` (hook), `brain_report.py`, `brain_view.py`, `brain_server.py` + `graph.html`, `brain_app.py` + `app.html` (desktop app), `brain_cli.py` + `bin/brain` / `bin/brain.cmd` (the `brain` command, any OS) | — |
| `templates/` | Starter files and rule blocks the installer copies | — |

Never hand-edit the **auto** files: they are rewritten.

## Rules for the agent

1. **Look before you start.** When past work, a decision, a path or a preference might matter,
   search here first (`Grep` over this folder, or `PROJECTS-INDEX.md` -> the project's sessions).
2. **Save what lasts.** At the end of work that produced something worth remembering, update:
   - `projects/<project>.md`: new paths, deploy facts, gotchas, what is done and what is open
   - `knowledge/<topic>.md`: a fix or technique that helps in other projects
   - `decisions/`: a choice with its reasons
   - `profile/me.md`: a new standing preference the user states
   Update an existing file rather than making a duplicate. Use absolute dates (2026-12-11, not "today").
3. **Never store secrets** (passwords, API keys, tokens, credential files). Write
   "key is in the env / vault" instead of the key itself.
4. Keep notes short and factual. Link related notes with relative markdown links.
5. Transcripts in `sessions/` are history: quote or summarise them, do not edit them.
