"""brain - use your Claude Brain from any folder, any terminal (Windows, macOS, Linux).

  brain note "text"            save a quick note (tagged with the folder you are in)
  brain note "text" -p NAME    save it into projects/NAME.md instead
  brain clip                   save whatever is on the clipboard as a note
  brain add <file|folder>      copy any file/folder from this computer into the brain
  brain find <text>            search everything  (add -n for curated notes only)
  brain last [N]               list the last N sessions (default 10)
  brain project [NAME]         show the note for NAME (default: current folder)
  brain report [period]        work report + timesheet (default: this week). Periods: today,
                               yesterday, week, lastweek, month, lastmonth, 7d, 30d,
                               2026-12-08, 2026-12-01..2026-12-11
                               options: -office | -personal, -p REPO, -copy, -open
  brain app                    open the Claude Brain desktop app (search, notes, report, graph)
  brain app --install-shortcut add it to the Start menu / Applications / app menu
  brain graph [port]           node graph website on http://127.0.0.1:4444 (Ctrl+C to stop)
  brain view                   open the visual dashboard (projects, sessions, notes, prompts)
  brain sync                   import every Claude transcript on this computer now
  brain status                 counts and latest session
  brain open                   open the brain folder in Explorer / Finder
  brain code                   open the brain folder in VS Code
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import webbrowser
from datetime import datetime
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
BRAIN = TOOLS.parent
INBOX = BRAIN / "inbox"
INDEX = BRAIN / "sessions" / "index.json"
HERE = Path.cwd()
IS_WIN, IS_MAC = os.name == "nt", sys.platform == "darwin"

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

CYAN, GREEN, YELLOW, RESET = ("\033[36m", "\033[32m", "\033[33m", "\033[0m") if sys.stdout.isatty() else ("",) * 4
if IS_WIN and CYAN:
    os.system("")  # enable ANSI colours in the Windows console


class Fail(Exception):
    pass


# ---- small helpers -------------------------------------------------------------------------------

def pop_flag(args, names):
    """Remove `-p VALUE` style flag from args and return VALUE (or None)."""
    for i, a in enumerate(args):
        if a.lower() in names:
            val = args[i + 1] if i + 1 < len(args) else ""
            del args[i:i + 2]
            return val
    return None


def pop_switch(args, names):
    hit = any(a.lower() in names for a in args)
    args[:] = [a for a in args if a.lower() not in names]
    return hit


def append(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.write(text)


def rel(p: Path) -> str:
    try:
        return str(p.relative_to(BRAIN))
    except ValueError:
        return str(p)


def open_path(target):
    target = str(target)
    if IS_WIN:
        os.startfile(target)  # noqa (Windows only)
    elif IS_MAC:
        subprocess.run(["open", target])
    else:
        subprocess.run(["xdg-open", target])


def get_clipboard() -> str:
    if IS_WIN:
        cmd = ["powershell", "-NoProfile", "-Command",
               "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-Clipboard -Raw"]
    elif IS_MAC:
        cmd = ["pbpaste"]
    else:
        cmd = ["wl-paste"] if shutil.which("wl-paste") else ["xclip", "-selection", "clipboard", "-o"]
    env = dict(os.environ, LANG=os.environ.get("LANG") or "en_US.UTF-8")
    r = subprocess.run(cmd, capture_output=True, env=env)
    return r.stdout.decode("utf-8", errors="replace")


def set_clipboard(text: str):
    env = dict(os.environ, LANG=os.environ.get("LANG") or "en_US.UTF-8")
    if IS_WIN:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".txt", delete=False) as f:
            f.write(text)
        try:
            subprocess.run(["powershell", "-NoProfile", "-Command",
                            f"Get-Content -Raw -Encoding UTF8 '{f.name}' | Set-Clipboard"], check=True)
        finally:
            os.unlink(f.name)
        return
    cmd = ["pbcopy"] if IS_MAC else (["wl-copy"] if shutil.which("wl-copy") else ["xclip", "-selection", "clipboard"])
    subprocess.run(cmd, input=text.encode("utf-8"), env=env, check=True)


def py(script, *args, capture=False):
    cmd = [sys.executable, str(TOOLS / script), *args]
    if capture:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        return r.returncode, r.stdout + r.stderr
    return subprocess.run(cmd).returncode, ""


def load_index():
    if not INDEX.exists():
        raise Fail("No sessions saved yet. Run `brain sync`, or use Claude Code once.")
    return list(json.loads(INDEX.read_text(encoding="utf-8")).values())


def save_note(text: str, project, kind: str):
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    if project:
        f = BRAIN / "projects" / f"{project}.md"
        if not f.exists():
            tpl = (BRAIN / "projects" / "_template.md").read_text(encoding="utf-8-sig")
            append(f, tpl.replace("<project folder name>", project))
        append(f, f"\n- {stamp} ({kind}): {text}\n")
    else:
        f = INBOX / f"{datetime.now():%Y-%m}.md"
        if not f.exists():
            append(f, f"# Inbox {datetime.now():%Y-%m}\n\nQuick captures. Ask Claude to sort them into "
                      "projects/, knowledge/ or decisions/.\n")
        append(f, f"\n## {stamp} - {kind} - from `{HERE.name}`\n\nFolder: `{HERE}`\n\n{text}\n")
    print(f"{GREEN}Saved to {rel(f)}{RESET}")


# ---- commands ------------------------------------------------------------------------------------

def cmd_note(args):
    p = pop_flag(args, ("-p", "-project", "--project"))
    text = " ".join(args).strip()
    if not text and not sys.stdin.isatty():
        text = sys.stdin.read().strip()  # some-command | brain note
    if not text:
        raise Fail('Nothing to save. Usage: brain note "text"')
    save_note(text, p, "note")


def cmd_clip(args):
    p = pop_flag(args, ("-p", "-project", "--project"))
    text = get_clipboard().strip()
    if not text:
        raise Fail("Clipboard has no text.")
    save_note(f"```text\n{text}\n```", p, "clipboard")


def cmd_add(args):
    if not args:
        raise Fail("Usage: brain add <file or folder> [more...]")
    month = f"{datetime.now():%Y-%m}"
    dest = INBOX / "files" / month
    dest.mkdir(parents=True, exist_ok=True)
    for item in args:
        src = Path(item).expanduser().resolve()
        if not src.exists():
            raise Fail(f"Not found: {item}")
        target = dest / f"{datetime.now():%Y-%m-%d}_{src.name}"
        if src.is_dir():
            shutil.copytree(src, target, dirs_exist_ok=True)
        else:
            shutil.copy2(src, target)
        save_note(f"Added file [`{src.name}`](files/{month}/{target.name}) from `{src}`", None, "file")


def cmd_find(args):
    notes_only = pop_switch(args, ("-n", "-notes", "--notes"))
    project = pop_flag(args, ("-project", "--project"))
    if not args:
        raise Fail("Usage: brain find <text> [-n]")
    needle = " ".join(args).lower()
    dirs = ["profile", "projects", "knowledge", "decisions", "prompts", "inbox", "memory-mirror"]
    if not notes_only:
        dirs.append("sessions")
    groups = []
    for d in dirs:
        base = BRAIN / d
        if not base.exists():
            continue
        for f in base.rglob("*.md"):
            try:
                lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            if project and project.lower() not in str(f).lower() and \
                    not any(l.startswith(f"project: {project}") for l in lines[:20]):
                continue
            hits = [(i + 1, l) for i, l in enumerate(lines) if needle in l.lower()]
            if hits:
                groups.append((f.stat().st_mtime, f, hits))
    total = 0
    for _, f, hits in sorted(groups, key=lambda g: g[0], reverse=True):
        total += len(hits)
        print(f"\n{CYAN}{rel(f)}  ({len(hits)} hits){RESET}")
        for n, line in hits[:3]:
            line = line.strip()
            print(f"   {n}: {line[:160] + '...' if len(line) > 160 else line}")
    print(f"\n{GREEN}{total} hits in {len(groups)} files{RESET}")


def cmd_last(args):
    n = int(args[0]) if args and args[0].isdigit() else 10
    rows = sorted(load_index(), key=lambda r: r["start"], reverse=True)[:n]
    if not rows:
        return
    wp = max(len("Project"), *(len(r["project"]) for r in rows))
    wt = min(70, max(len("Session"), *(len(r["title"]) for r in rows)))
    print(f"\n{'Date':<16} {'Project':<{wp}} {'Session':<{wt}} Turns")
    print(f"{'-' * 16} {'-' * wp} {'-' * wt} -----")
    for r in rows:
        print(f"{r['start']:<16} {r['project']:<{wp}} {r['title'][:wt]:<{wt}} {r['turns']:>5}")
    print()


def cmd_project(args):
    name = args[0] if args else HERE.name
    f = BRAIN / "projects" / f"{name}.md"
    if f.exists():
        print(f.read_text(encoding="utf-8-sig"))
        return
    print(f"{YELLOW}No note yet for '{name}'. Sessions for it:{RESET}")
    idx = BRAIN / "PROJECTS-INDEX.md"
    if idx.exists():
        lines = idx.read_text(encoding="utf-8").splitlines()
        for i, l in enumerate(lines):
            if l.startswith(f"## {name} "):
                print("\n".join(lines[i + 1:i + 11]))


def cmd_report(args):
    copy = pop_switch(args, ("-copy", "-c", "--copy"))
    opn = pop_switch(args, ("-open", "-o", "--open"))
    office = pop_switch(args, ("-office", "--office"))
    personal = pop_switch(args, ("-personal", "--personal"))
    repo = pop_flag(args, ("-p", "-repo", "--repo"))
    extra = args[:1]
    if repo:
        extra += ["--repo", repo]
    if office:
        extra += ["--scope", "office"]
    elif personal:
        extra += ["--scope", "personal"]
    code, out = py("brain_report.py", *extra, capture=True)
    print(out, end="")
    saved = next((l[7:].strip() for l in reversed(out.splitlines()) if l.startswith("Saved: ")), "")
    if copy and saved:
        set_clipboard(Path(saved).read_text(encoding="utf-8"))
        print(f"{GREEN}Copied to clipboard.{RESET}")
    if opn and saved:
        open_path(saved)
    return code


def cmd_graph(args):
    port = args[0] if args and args[0].isdigit() else "4444"
    with socket.socket() as s:
        busy = s.connect_ex(("127.0.0.1", int(port))) == 0
    if busy:
        print(f"{GREEN}Already running at http://127.0.0.1:{port}{RESET}")
        webbrowser.open(f"http://127.0.0.1:{port}")
        return 0
    try:
        return py("brain_server.py", port)[0]
    except KeyboardInterrupt:
        return 0


def cmd_app(args):
    """Start the desktop app detached, so this terminal is free at once (the app stops when its window closes)."""
    script = str(TOOLS / "brain_app.py")
    if any(a.startswith("--") and a not in ("--browser", "--port") for a in args) or "-h" in args:
        return py("brain_app.py", *args)[0]  # --install-shortcut, --help, ...: run in the foreground
    if IS_WIN:
        exe = Path(sys.executable).with_name("pythonw.exe")
        subprocess.Popen([str(exe if exe.exists() else sys.executable), script, *args],
                         creationflags=0x00000008 | 0x00000200, close_fds=True)
    else:
        subprocess.Popen([sys.executable, script, *args], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"{GREEN}Claude Brain app opening (http://127.0.0.1:4445). Close its window to stop it.{RESET}")


def cmd_view(args):
    no_browser = pop_switch(args, ("-nobrowser", "--no-browser"))
    sys.path.insert(0, str(TOOLS))
    import brain_view
    out = brain_view.build()
    if not no_browser:
        open_path(out)
    print(f"{GREEN}Dashboard: {out}{RESET}")


def cmd_status(args):
    rows = load_index()
    latest = max(rows, key=lambda r: r["start"]) if rows else None

    def count(d):
        base = BRAIN / d
        return sum(1 for f in base.rglob("*.md") if not f.name.startswith("_")) if base.exists() else 0

    print(f"{CYAN}Brain:     {BRAIN}{RESET}")
    print(f"Sessions:  {len(rows)} across {len({r['project'] for r in rows})} projects")
    if latest:
        print(f"Latest:    {latest['start']}  {latest['project']}  {latest['title']}")
    print(f"Projects notes: {count('projects')}   Knowledge: {count('knowledge')}   "
          f"Decisions: {count('decisions')}   Inbox files: {count('inbox')}")


def cmd_code(args):
    code = shutil.which("code")
    if not code:
        raise Fail("VS Code's `code` command was not found on PATH.")
    subprocess.run([code, str(BRAIN)])


COMMANDS = {
    "note": cmd_note, "clip": cmd_clip, "add": cmd_add, "find": cmd_find, "last": cmd_last,
    "project": cmd_project, "report": cmd_report, "graph": cmd_graph, "app": cmd_app, "view": cmd_view,
    "status": cmd_status, "code": cmd_code,
    "sync": lambda a: py("brain_save.py", "backfill")[0],
    "open": lambda a: open_path(BRAIN),
}


def main(argv):
    if not argv or argv[0].lower() not in COMMANDS:
        known = not argv or argv[0].lower() in ("help", "-h", "--help")
        print(("" if known else f"Unknown command '{argv[0]}'.\n\n") + __doc__.rstrip())
        return 0 if known else 1
    try:
        return COMMANDS[argv[0].lower()](list(argv[1:])) or 0
    except Fail as ex:
        print(f"{YELLOW}{ex}{RESET}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
