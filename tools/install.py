"""Claude Brain installer (run through install.ps1 on Windows or install.sh on macOS / Linux,
or directly: python tools/install.py).

What it does, for the current user only (never org/managed settings):
  1. Creates the brain folders and seeds INDEX.md / profile/me.md (never overwrites your files).
  2. Claude Code: adds the SessionStart / Stop / SessionEnd hooks to ~/.claude/settings.json,
     the "Claude Brain" section to ~/.claude/CLAUDE.md and the /brain command.
  3. Other AI tools found on this computer get a "Claude Brain" rules block so they read and write
     the same notes: Antigravity + Gemini CLI (~/.gemini/GEMINI.md and a /brain workflow),
     Codex (~/.codex/AGENTS.md), Windsurf (global_rules.md).
Every file it changes is backed up once as <name>.brain-backup. Re-running is safe (idempotent).

  python tools/install.py [--dry-run] [--uninstall] [--only claude,antigravity,codex,windsurf]
                          [--no-app] [--home PATH]      (home override, for testing)
"""
import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path

BRAIN = Path(__file__).resolve().parent.parent
TPL = BRAIN / "templates"
BEGIN = "<!-- claude-brain:begin (managed by the Claude Brain installer; edit the template, not this block) -->"
END = "<!-- claude-brain:end -->"
BLOCK_RE = re.compile(re.escape(BEGIN.split(" (")[0]) + r".*?" + re.escape(END), re.S)
LEGACY_RE = re.compile(r"(?ms)^## Claude Brain\b.*?(?=^## |\Z)")  # section written by hand before the installer existed

DIRS = ["profile", "projects", "knowledge", "decisions", "prompts", "inbox", "sessions", "reports",
        "memory-mirror", "config-backup"]
SEEDS = {"INDEX.md": "INDEX.md", "profile/me.md": "profile/me.md",
         "tools/brain.config.json": "brain.config.example.json"}


class Ctx:
    def __init__(self, home: Path, dry: bool):
        self.home, self.dry = home, dry
        self.log = []

    def say(self, what, path, note=""):
        self.log.append((what, str(path), note))
        print(f"  {what:<10} {path}{('  (' + note + ')') if note else ''}")


def rd(path: Path) -> str:
    """Read text; tolerates the UTF-8 BOM that Windows editors add."""
    return path.read_text(encoding="utf-8-sig")


def render(text: str) -> str:
    return text.replace("{{BRAIN}}", str(BRAIN)).replace("{{BRAIN_FWD}}", BRAIN.as_posix())


def tpl(name: str) -> str:
    return render((TPL / name).read_text(encoding="utf-8"))


def write(ctx: Ctx, path: Path, new: str, label: str):
    old = rd(path) if path.exists() else None
    if old == new:
        ctx.say("ok", path, "already up to date")
        return
    ctx.say("update" if old is not None else "create", path, label)
    if ctx.dry:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    bak = path.with_name(path.name + ".brain-backup")
    if old is not None and not bak.exists():
        shutil.copy2(path, bak)
    path.write_text(new, encoding="utf-8", newline="\n")


def upsert_block(ctx: Ctx, path: Path, body: str, label: str, legacy: bool = False):
    block = f"{BEGIN}\n{body.strip()}\n{END}"
    old = rd(path) if path.exists() else ""
    if BLOCK_RE.search(old):
        new = BLOCK_RE.sub(lambda m: block, old, count=1)
    elif legacy and LEGACY_RE.search(old):
        new = LEGACY_RE.sub(lambda m: block + "\n\n", old, count=1)
    else:
        new = (old.rstrip() + "\n\n" if old.strip() else "") + block + "\n"
    write(ctx, path, new, label)


def remove_block(ctx: Ctx, path: Path):
    if not path.exists():
        return
    old = rd(path)
    if not BLOCK_RE.search(old):
        return
    new = BLOCK_RE.sub("", old, count=1).strip()
    ctx.say("remove", path, "Claude Brain block")
    if ctx.dry:
        return
    if new:
        path.write_text(new + "\n", encoding="utf-8", newline="\n")
    else:
        path.unlink()


# ---- Claude Code ---------------------------------------------------------------------------------

def hook_entries():
    # Windows: `python` (python3 is often the Microsoft Store stub). macOS / Linux: `python3`.
    exe = "python" if os.name == "nt" else "python3"
    py = f'{exe} "{(BRAIN / "tools" / "brain_save.py").as_posix()}"'
    run = lambda mode: f"{py} {mode} 2>/dev/null || true"
    return {
        "SessionStart": {"type": "command", "command": run("start"), "timeout": 15},
        "Stop": {"type": "command", "command": run("stop"), "timeout": 60, "async": True},
        "SessionEnd": {"type": "command", "command": run("stop"), "timeout": 60},
    }


def is_brain_group(group) -> bool:
    return any("brain_save.py" in (h.get("command") or "") for h in group.get("hooks", []))


def merge_hooks(ctx: Ctx, settings: Path, remove: bool = False):
    try:
        data = json.loads(rd(settings)) if settings.exists() else {}
    except json.JSONDecodeError as ex:
        ctx.say("SKIPPED", settings, f"not valid JSON ({ex}); fix it, then run the installer again")
        return
    hooks = data.setdefault("hooks", {})
    for event in ("SessionStart", "Stop", "SessionEnd"):
        groups = [g for g in hooks.get(event, []) if not is_brain_group(g)]  # drop old brain hooks (also fixes a moved folder)
        if not remove:
            groups.append({"hooks": [hook_entries()[event]]})
        if groups:
            hooks[event] = groups
        else:
            hooks.pop(event, None)
    if not hooks:
        data.pop("hooks", None)
    write(ctx, settings, json.dumps(data, indent=2, ensure_ascii=False) + "\n", "brain hooks")


def install_claude(ctx: Ctx):
    print("Claude Code")
    ch = ctx.home / ".claude"
    merge_hooks(ctx, ch / "settings.json")
    upsert_block(ctx, ch / "CLAUDE.md", tpl("claude-global-block.md"), "Claude Brain section", legacy=True)
    write(ctx, ch / "commands" / "brain.md", tpl("brain-command.md"), "/brain command")


def uninstall_claude(ctx: Ctx):
    print("Claude Code")
    ch = ctx.home / ".claude"
    merge_hooks(ctx, ch / "settings.json", remove=True)
    remove_block(ctx, ch / "CLAUDE.md")
    cmd = ch / "commands" / "brain.md"
    if cmd.exists() and "Claude Brain" in cmd.read_text(encoding="utf-8", errors="replace"):
        ctx.say("remove", cmd)
        if not ctx.dry:
            cmd.unlink()


# ---- Other AI tools ------------------------------------------------------------------------------

def agent_targets(home: Path):
    """id -> (label, detect dir, [(file, kind)]). kind: block = managed block, file = whole file."""
    return {
        "antigravity": ("Antigravity / Gemini CLI", home / ".gemini",
                        [(home / ".gemini" / "GEMINI.md", "block", "agent-rules.md"),
                         (home / ".gemini" / "antigravity" / "global_workflows" / "brain.md", "file", "antigravity-workflow.md")]),
        "codex": ("Codex CLI", home / ".codex", [(home / ".codex" / "AGENTS.md", "block", "agent-rules.md")]),
        "windsurf": ("Windsurf", home / ".codeium" / "windsurf",
                     [(home / ".codeium" / "windsurf" / "memories" / "global_rules.md", "block", "agent-rules.md")]),
    }


def install_agents(ctx: Ctx, only):
    for key, (label, detect, files) in agent_targets(ctx.home).items():
        if only and key not in only:
            continue
        if not detect.exists():
            print(f"{label}: not found on this computer ({detect}), skipped. "
                  f"Install it, then run the installer again.")
            continue
        print(label)
        for path, kind, src in files:
            if kind == "block":
                upsert_block(ctx, path, tpl(src), "Claude Brain rules")
            else:
                write(ctx, path, tpl(src), "/brain workflow")


def uninstall_agents(ctx: Ctx, only):
    for key, (label, detect, files) in agent_targets(ctx.home).items():
        if only and key not in only:
            continue
        for path, kind, _ in files:
            if kind == "block":
                remove_block(ctx, path)
            elif path.exists() and "Claude Brain" in path.read_text(encoding="utf-8", errors="replace"):
                ctx.say("remove", path)
                if not ctx.dry:
                    path.unlink()


# ---- Desktop app launcher -----------------------------------------------------------------------

def app_shortcut(ctx: Ctx, remove: bool = False):
    sys.path.insert(0, str(BRAIN / "tools"))
    import brain_app
    print("Desktop app")
    all_paths = brain_app.shortcut_paths(ctx.home)
    paths = [p for i, p in enumerate(all_paths) if remove or i == 0 or p.parent.exists()]
    if remove:
        paths = [p for p in paths if p.exists()]
        if ctx.dry:
            for p in paths:
                ctx.say("remove", p)
        elif paths:
            brain_app.remove_shortcut(ctx.home)
        return
    if ctx.dry:
        for p in paths:
            ctx.say("update" if p.exists() else "create", p, "Claude Brain app launcher")
    else:
        try:
            brain_app.install_shortcut(ctx.home)
        except Exception as ex:  # noqa: BLE001  (a launcher is a nice-to-have, never fail the install)
            print(f"  could not create the app launcher ({ex}); run: python tools/brain_app.py --install-shortcut")


# ---- Brain folder --------------------------------------------------------------------------------

def seed(ctx: Ctx):
    print("Brain folder")
    for d in DIRS:
        p = BRAIN / d
        if not p.exists():
            ctx.say("create", p)
            if not ctx.dry:
                p.mkdir(parents=True, exist_ok=True)
    for dest, src in SEEDS.items():
        target = BRAIN / dest
        if target.exists():
            continue
        ctx.say("create", target, "starter file")
        if not ctx.dry:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(TPL / src, target)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="show what would change, change nothing")
    ap.add_argument("--uninstall", action="store_true", help="remove hooks / blocks / commands (your notes stay)")
    ap.add_argument("--only", default="", help="comma list: claude,antigravity,codex,windsurf (default: all that are found)")
    ap.add_argument("--no-app", action="store_true", help="do not add the Claude Brain app to the Start menu / Applications")
    ap.add_argument("--home", default="", help="use this folder as the user's home (testing)")
    a = ap.parse_args()

    home = Path(a.home).expanduser().resolve() if a.home else Path.home()
    only = {x.strip().lower() for x in a.only.split(",") if x.strip()}
    ctx = Ctx(home, a.dry_run)
    print(f"Claude Brain at {BRAIN}\nUser home     {home}{'   [DRY RUN]' if a.dry_run else ''}\n")

    if a.uninstall:
        if not only or "claude" in only:
            uninstall_claude(ctx)
        uninstall_agents(ctx, only - {"claude"})
        if not only:
            app_shortcut(ctx, remove=True)
        print("\nUninstalled. Your notes in the brain folder were not touched.")
        return
    seed(ctx)
    if not only or "claude" in only:
        install_claude(ctx)
    install_agents(ctx, only - {"claude"})
    if not a.no_app and not only:
        app_shortcut(ctx)
    print("\nDry run only: nothing was changed." if a.dry_run else "\nDone.")


if __name__ == "__main__":
    sys.exit(main())
