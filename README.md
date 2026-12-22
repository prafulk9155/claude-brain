# 🧠 Claude Brain

One folder that remembers everything you do with AI coding tools, in plain markdown, so nothing is
lost when you switch model, login, laptop or tool.

- **Claude Code** saves every session automatically and starts each new session with your profile
  and the current project's note.
- **Antigravity, Gemini CLI, Codex and Windsurf** get the same rules, so they read and write the same notes.
- **Windows, macOS and Linux.**
- **The Claude Brain app**: a light desktop app (Windows, macOS, Linux) to search, read and edit
  notes, browse projects and sessions, make reports and see the graph. No install, no dependencies.
- **The `brain` command** works in any terminal: quick notes, search, work reports and timesheets,
  a dashboard and a node graph.

**Private to your computer.** The installer only changes your own user's config (never org or
Enterprise settings). The repo holds tools and templates only. Your notes, sessions and profile are
git-ignored, so pushing the repo never publishes your data. Do not remove those ignore rules.

---

## Preview

![Overview: counts, activity, recent sessions and notes](docs/images/app-home.png)

| Node graph | Work report |
|---|---|
| ![Graph of projects, sessions and notes](docs/images/app-graph.png) | ![Work report with a timesheet](docs/images/app-report.png) |

All projects and sessions shown are made-up sample data.

---

## Contents
[Requirements](#requirements) · [Install (Windows)](#install-windows) · [Install (macOS / Linux)](#install-macos--linux) · [First steps](#first-steps-after-installing) ·
[Daily use](#daily-use) · [Desktop app](#the-desktop-app) · [`brain` command](#the-brain-command-any-terminal-any-folder) ·
[`/brain` in the AI tools](#brain-inside-claude-code-and-antigravity) ·
[Automatic](#what-happens-automatically-claude-code) · [Folders](#folders) ·
[Configuration](#configuration) · [Update, move, uninstall](#update-move-uninstall) ·
[New computer](#setting-up-a-new-computer) · [Troubleshooting](#troubleshooting) · [Privacy](#privacy)

---

## Requirements

| Needs | Windows | macOS | Linux |
|---|---|---|---|
| Python 3.8+ | `winget install Python.Python.3.12` (check: `python --version`) | `xcode-select --install` or `brew install python` (check: `python3 --version`) | `sudo apt install python3` |
| Git | `winget install Git.Git` | comes with `xcode-select --install` | `sudo apt install git` |
| At least one AI tool | Claude Code, Antigravity, Gemini CLI, Codex or Windsurf | same | same |

No admin rights are needed (only to install Python or Git, if you don't have them).

## Install (Windows)

```powershell
git clone <repo-url> $HOME\claude-brain
cd $HOME\claude-brain
.\install.ps1 -DryRun      # optional: list what it will change, change nothing
.\install.ps1 -Sync        # install, and import your existing Claude Code sessions
```

Or double-click `install.cmd`. Then **open a new terminal** (so `brain` is on your PATH) and
restart any open AI tool.

## Install (macOS / Linux)

```bash
git clone <repo-url> ~/claude-brain
cd ~/claude-brain
bash install.sh --dry-run    # optional: list what it will change, change nothing
bash install.sh --sync       # install, and import your existing Claude Code sessions
```

On macOS you can also double-click `install.command` in Finder. Then **open a new terminal** (or
run `source ~/.zshrc`) and restart any open AI tool.
The installer adds `tools/bin` to your PATH through a marked block in `~/.zshrc` (and `~/.bashrc` /
`~/.bash_profile` if you have them). On macOS the hooks call `python3`.

The folder can live anywhere (for example `D:\claude-brain` or `~/Documents/claude-brain`). The hooks
and rules point to wherever you ran the installer from.

### Installer options
| Windows (`install.ps1`) | macOS / Linux (`install.sh`) | Does |
|---|---|---|
| *(none)* | *(none)* | Install, or update an existing install. Safe to run again |
| `-DryRun` | `--dry-run` | List what would change, change nothing |
| `-Sync` | `--sync` | Also import every Claude Code transcript already on this computer |
| `-Only claude,antigravity` | `--only claude,antigravity` | Only these tools (`claude`, `antigravity`, `codex`, `windsurf`) |
| `-NoPath` | `--no-path` | Don't add the `brain` command to your PATH |
| `-NoApp` | `--no-app` | Don't add the Claude Brain app to the Start menu / Desktop / Applications / app menu |
| `-Uninstall` | `--uninstall` | Remove hooks, rules blocks and the PATH entry (your notes stay) |

### What the installer changes
| Where | What |
|---|---|
| This folder | Creates `profile/`, `projects/`, `knowledge/`, `decisions/`, `inbox/` ... plus a starter `INDEX.md`, `profile/me.md` and `tools/brain.config.json` (never overwrites yours) |
| `~/.claude/settings.json` | Adds the SessionStart, Stop and SessionEnd hooks (merged; your other hooks are kept) |
| `~/.claude/CLAUDE.md` | Adds the "Claude Brain" section so every session searches and updates the brain |
| `~/.claude/commands/brain.md` | The `/brain` command |
| Antigravity / Gemini CLI | `~/.gemini/GEMINI.md` rules block + `~/.gemini/antigravity/global_workflows/brain.md` (`/brain` workflow) |
| Codex CLI | `~/.codex/AGENTS.md` rules block |
| Windsurf | `~/.codeium/windsurf/memories/global_rules.md` rules block |
| App launcher | "Claude Brain" in the Start menu and on the Desktop (Windows), `~/Applications/Claude Brain.app` (macOS), `~/.local/share/applications/claude-brain.desktop` (Linux) |
| PATH | Adds `tools/bin` so `brain` works in any terminal: your user PATH on Windows, a marked block in `~/.zshrc` / `~/.bashrc` on macOS / Linux |

- Tools that aren't installed are skipped. Install them later and run the installer again.
- Every file it changes is backed up once as `<name>.brain-backup` next to the original.
- Rules go in a block between `<!-- claude-brain:begin -->` and `<!-- claude-brain:end -->`.
  Anything you write outside that block is kept. Edit `templates/` rather than the block itself:
  the next install rewrites it.
- **Cursor and Copilot** have no global rules file. Paste `templates/agent-rules.md` into their rules
  settings and replace `{{BRAIN}}` with this folder's path.

## First steps after installing

1. **Check it works:** open a new terminal and run `brain status`.
2. **Tell the AI who you are:** in Claude Code, say *"update my brain profile"* and describe your
   role, stack and how you like to work. This fills `profile/me.md`, which every session reads.
3. **Set the office/personal split** (optional): see [Configuration](#configuration).
4. **Look around:** open the **Claude Brain** app (Start menu / Applications / app menu, or `brain app`).

## Daily use

You mostly don't have to do anything: Claude Code saves every session by itself. A few habits help:

- **At the end of real work**, say `/brain update` (or "save this to my brain") so the project note
  gets the paths, gotchas and open work. The next session, in any tool or model, starts from there.
- **Fixed something tricky?** `/brain save how we fixed X` puts it in `knowledge/` for every project.
- **Made a choice?** `/brain save decision: we use Y because Z` puts it in `decisions/`.
- **Quick thought, any terminal:** `brain note "check the cache TTL on staging"`. Later, say
  `/brain sort-inbox` to file the notes.
- **Stand-up or timesheet:** `brain report yesterday` or `brain report week -copy`.

## The desktop app

A light app for your brain on Windows, macOS and Linux. It needs only Python (standard library):
a small server on `127.0.0.1:4445` (local only) shown in its own window, using Edge, Chrome,
Chromium or Brave in app mode (no tabs, no address bar). With none of those it opens in your
default browser. It stops by itself when you close the window, so it uses nothing in the background.

**Open it:** the "Claude Brain" launcher the installer adds, `brain app` in any terminal, or
double-click `app.cmd` (Windows) / `app.command` (macOS). Opening it again while it runs just shows
another window.

| Page | What you can do |
|---|---|
| Home | Counts, sessions per week, recent sessions and recently changed notes |
| Search (`Ctrl K`) | Search everything as you type; tick "notes only" to skip transcripts. Click a hit to open it with the words highlighted |
| Notes | Read every note; **edit** profile, project, knowledge, decision, prompt and inbox notes (`Ctrl S` saves); make new ones with `+` |
| Projects | Every project with its note, Claude memories and sessions; filter office / personal |
| Sessions | All sessions, filter by text, ticket, project or date |
| Report | Work report + timesheet for any period, office / personal / one project; copy it |
| Graph | The node graph |
| Quick note (`Ctrl N`) | Save a thought to the inbox or straight into a project note |

Also: **Sync sessions** (import transcripts now), **Open folder**, open any note in your editor or
show it in Explorer / Finder. Sessions, memories and reports are read-only in the app.

| Command | Does |
|---|---|
| `brain app` | Open the app |
| `brain app --install-shortcut` / `--remove-shortcut` | Add / remove the launcher yourself |
| `brain app --browser` | Use the default browser instead of an app window |
| `brain app --port 4446` | Another port |

Set `BRAIN_APP_BROWSER` to a browser's path to choose which one draws the window. The window keeps
its own small browser profile (`%LOCALAPPDATA%\claude-brain-app`, `~/Library/Caches/claude-brain-app`
or `~/.cache/claude-brain-app`), separate from your normal browsing. Every write needs a per-run key
that only the app's own page has, and requests from any other site or host name are refused.

## The `brain` command (any terminal, any folder)

| Command | Does |
|---|---|
| `brain` | Show all commands |
| `brain note "text"` | Quick note to `inbox/YYYY-MM.md`, tagged with the current folder. `-p NAME` appends it to `projects/NAME.md` instead. Also works piped: `git log -5 \| brain note` |
| `brain clip` | Save the clipboard text as a note (`-p NAME` works too). Linux needs `xclip` or `wl-clipboard` |
| `brain add <file or folder> ...` | Copy files into `inbox/files/YYYY-MM/` and note where they came from |
| `brain find <text>` | Search everything. `-n` = curated notes only (no transcripts) |
| `brain last [N]` | The last N sessions (default 10) |
| `brain project [NAME]` | Show a project's note (default: the current folder's name) |
| `brain report [period]` | Work report + timesheet, saved to `reports/` (default: this week) |
| `brain app` | Open the [desktop app](#the-desktop-app) |
| `brain view` | Build and open the dashboard (`brain-dashboard.html`), with copy-prompt buttons |
| `brain graph [port]` | Node graph of projects, memories, sessions and notes at http://127.0.0.1:4444 (local only; Ctrl+C stops it). Or double-click `graph.cmd` (Windows) / `graph.command` (macOS) |
| `brain sync` | Import every Claude Code transcript on this computer now |
| `brain status` | Counts and the latest session |
| `brain open` / `brain code` | Open the folder in Explorer or Finder / VS Code |

### Reports
Periods: `today`, `yesterday`, `week`, `lastweek`, `month`, `lastmonth`, `7d`, `30d`, a date
(`2026-12-08`) or a range (`2026-12-01..2026-12-11`).
Options: `-office` or `-personal`, `-p REPO` (one repo), `-copy` (to clipboard), `-open` (open the file).

Time is *active time with Claude*: gaps of up to 15 minutes between messages count in full, longer
gaps count as 2 minutes. Meetings and work outside Claude aren't included, so treat it as a floor.
Ticket keys (like `ABC-1234`) found in the sessions are listed per day.

## `/brain` inside Claude Code and Antigravity

| Command | Does |
|---|---|
| `/brain save <what>` | Saves it in the right place: project note, `knowledge/`, `decisions/` or `profile/me.md` |
| `/brain find <text>` | Searches notes first, then sessions, and answers with file paths |
| `/brain update` | Refreshes the current project's note from this conversation and recent sessions |
| `/brain status` | Summary of the brain |
| `/brain report [period]` | Stand-up summary grouped by ticket, plus timesheet totals |
| `/brain sort-inbox` | Files each inbox note into the right place |

In Gemini CLI, Codex and Windsurf there is no `/brain` command, but the rules block tells them where
the brain is, so plain requests work: *"save this to my brain"*, *"check my brain for the deploy steps"*.

## What happens automatically (Claude Code)

| When | What |
|---|---|
| Session starts | Claude is given your `profile/me.md` and the current project's note (`projects/<folder-name>.md`) |
| Claude finishes a reply | The session is saved to `sessions/YYYY-MM/`, and `SESSIONS.md`, `PROJECTS-INDEX.md` and the dashboard are rebuilt (runs in the background) |
| Same time | Claude's per-project auto-memory is copied to `memory-mirror/`; global config (secrets removed) to `config-backup/` |

Claude Code deletes its own transcripts after 30 days; the copies here are kept.
Other tools have no hooks and keep history in their own formats, so they follow the rules and write
notes by hand (or you run `brain note`).

## Folders

| Path | What | Written by |
|---|---|---|
| `INDEX.md` | Map of the brain | you / the AI |
| `profile/me.md` | Who you are, how you like to work, standing rules | you / the AI |
| `projects/<folder>.md` | One note per project: purpose, paths, stack, run, deploy, gotchas, open work (from `projects/_template.md`) | the AI |
| `knowledge/` | Reusable fixes and how-tos | the AI |
| `decisions/` | `YYYY-MM-DD-topic.md`: choices and why | the AI |
| `prompts/` | Prompts worth reusing | you |
| `inbox/` | Captures from `brain note` / `clip` / `add` | you |
| `sessions/`, `SESSIONS.md`, `PROJECTS-INDEX.md`, `brain-dashboard.html`, `memory-mirror/`, `config-backup/`, `reports/` | History and reports | **automatic: don't edit** |
| `tools/` | Scripts (`install.py`, `brain_save.py`, `brain_report.py`, `brain_view.py`, `brain_server.py`, `brain_app.py` + `app.html` = the desktop app, `brain_cli.py` = the `brain` command) | — |
| `templates/` | What the installer copies; edit these to change the rules | — |

`CLAUDE.md` in this folder is the operating manual every AI follows when it works in the brain.

## Configuration

Both files are git-ignored (personal).

**`tools/brain.config.json`**: repos under `office_root` count as office work, the rest as
personal. This drives `brain report -office` / `-personal`.
```json
{ "office_root": "D:\\work\\projects" }
```
On macOS: `{ "office_root": "/Users/you/work" }`.

**`tools/ticket-prefixes.txt`** (optional): your real Jira project keys, one per line (for example
`ABC`). When present, only those keys count as tickets, so other codes that look like tickets don't.

**Changing the rules the AI follows:** edit the files in `templates/` (`claude-global-block.md`,
`agent-rules.md`, `brain-command.md`, `antigravity-workflow.md`), then run the installer again.

### Keeping your own files private
Your notes, sessions and profile are already git-ignored. For anything else you add to the repo and
want kept out of git, mark it private in one of these ways (`.gitignore` blocks them everywhere):

| Mark it as | Example |
|---|---|
| Put it in a folder named `private/` | `tools/private/my-script.ps1` |
| Add `.private` to the name | `setup.private.ps1`, `notes.private.md` |
| Add `.local` to the name | `brain.local.json` |

Secret-looking files (`.env`, `*.key`, `*.pem`, names with `secret` or `credential`) and installer
backups (`*.brain-backup`) are blocked too. Check before a commit with `git status`, or test one
path with `git check-ignore -v <path>`.

## Update, move, uninstall

- **Update:** `git pull`, then `.\install.ps1` (macOS / Linux: `bash install.sh`).
- **Move the folder:** move it, then run the installer from the new place. Old hooks and the old
  PATH entry are replaced.
- **Uninstall:** `.\install.ps1 -Uninstall` (macOS / Linux: `bash install.sh --uninstall`). Hooks, rules blocks, `/brain` and the PATH entry are
  removed; your notes stay. Delete the folder yourself if you want them gone.

## Setting up a new computer

Your notes are not in git, so copy them across yourself:

Moving between Windows and a Mac works the same way: the notes are plain markdown.

1. Install the tools on the new computer: clone + run the installer, or use the one-command
   bootstrap, which clones to `~/claude-brain` (or pulls if it's there) and installs. This needs the
   repo pushed somewhere; set `$DefaultRepo` in `bootstrap.ps1` / `DEFAULT_REPO` in `bootstrap.sh`
   to skip passing the URL.
   ```powershell
   # Windows
   $env:BRAIN_REPO = '<repo-url>'; irm <raw-url>/bootstrap.ps1 | iex
   ```
   ```bash
   # macOS / Linux
   BRAIN_REPO=<repo-url> sh -c "$(curl -fsSL <raw-url>/bootstrap.sh)"
   ```
   For a private repo, download the script and run it from a terminal where Git can sign in:
   `sh bootstrap.sh <repo-url>` or `.\bootstrap.ps1 -RepoUrl <repo-url>`.
2. Copy your personal folders from the old computer (`profile/`, `projects/`, `knowledge/`,
   `decisions/`, `prompts/`, `inbox/`, `sessions/`, `memory-mirror/`) over a private channel: a USB
   drive, or a private, encrypted backup. Not a shared or public place.
3. Run the installer once more, then `brain status`.

## Troubleshooting

| Problem | Fix |
|---|---|
| `brain` is not recognized / `command not found` | Open a **new** terminal. Still missing: run the installer again. Windows: check `tools\bin` is in your user PATH. macOS: check the `claude-brain` block is in `~/.zshrc` |
| macOS: `permission denied` running `brain`, or `install.command` won't open | `chmod +x ~/claude-brain/tools/bin/brain ~/claude-brain/*.command` (the installer does this for `brain`). If macOS says the file is from an unidentified developer: right-click > Open, or run `bash install.sh` in Terminal |
| macOS: `python3` asks to install developer tools | Accept, or `brew install python`, then run `bash install.sh` again |
| "Python 3.8+ was not found" | Install Python (tick "Add python.exe to PATH"), then open a new terminal. If `python` opens the Microsoft Store, turn off its alias in *Settings > Apps > Advanced app settings > App execution aliases* |
| Windows: scripts are blocked (execution policy) | Use `install.cmd`, or `powershell -ExecutionPolicy Bypass -File .\install.ps1` |
| Sessions aren't being saved | Check `~/.claude/settings.json` has hooks that run `brain_save.py`; run the installer again; then `brain sync` to catch up. macOS / Linux: check `python3 --version` works in a terminal |
| Installer says `SKIPPED ... not valid JSON` | Fix the JSON in that file (a stray comma is common), then run the installer again |
| An AI tool doesn't know about the brain | Restart the tool. If it was installed after the brain, run the installer again |
| The app opens in a browser tab, not its own window | No Edge / Chrome / Chromium / Brave found. Install one, or set `BRAIN_APP_BROWSER` to its path |
| The app says port 4445 is in use | Another program has it: `brain app --port 4446` |
| `brain graph` says the port is busy | It's already running and opens in the browser; or use another port: `brain graph 4500` |
| `brain status` / `last` errors on a fresh install | No sessions yet: run `brain sync`, or use Claude Code once |

## Privacy

Session copies contain whatever you typed or pasted. Common key formats are replaced with
`[REDACTED]` when saved, but not every secret can be caught, so don't paste secrets into AI chats.
Keep this folder's data out of shared drives, team repos, and org-wide AI settings.
