"""Claude Brain - auto-save engine.

Modes (first argument):
  stop      Hook mode (Stop / SessionEnd). Reads hook JSON on stdin, saves that
            session as readable markdown, mirrors all project memories, backs up
            config, and rebuilds SESSIONS.md.
  start     Hook mode (SessionStart). Prints brain context (profile + current
            project note) so every new Claude session starts with your brain.
  backfill  Import every transcript still present in ~/.claude/projects.

Everything is plain markdown, so any model / any login can read it.
"""
import json
import os
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

BRAIN = Path(__file__).resolve().parent.parent
CLAUDE_HOME = Path.home() / ".claude"
PROJECTS_DIR = CLAUDE_HOME / "projects"
SESSIONS = BRAIN / "sessions"
INDEX_JSON = SESSIONS / "index.json"

SECRET_PATTERNS = [
    re.compile(r"sk-ant-[A-Za-z0-9_\-]{20,}"),
    re.compile(r"sk-[A-Za-z0-9_\-]{32,}"),
    re.compile(r"freellmapi-[A-Za-z0-9]{20,}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9\-]{20,}"),
    re.compile(r"eyJ[A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-]{10,}"),
]
SECRET_KEY_RE = re.compile(r"TOKEN|KEY|SECRET|PASSWORD|PASSWD|CREDENTIAL", re.I)


def redact(text: str) -> str:
    for p in SECRET_PATTERNS:
        text = p.sub("[REDACTED]", text)
    return text


def slug(s: str, n: int = 40) -> str:
    s = re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower()
    return s[:n] or "session"


def project_name(cwd: str) -> str:
    if not cwd:
        return "unknown"
    name = Path(cwd.replace("\\", "/")).name
    return name or "unknown"


def strip_noise(text: str) -> str:
    text = re.sub(r"<system-reminder>.*?</system-reminder>", "", text, flags=re.S)
    text = re.sub(r"<(local-command-[a-z]+|command-[a-z]+)>.*?</\1>", "", text, flags=re.S)
    return text.strip()


def short_tool(name: str, inp: dict) -> str:
    if not isinstance(inp, dict):
        return name
    for k in ("file_path", "path", "command", "pattern", "url", "query", "description", "skill"):
        v = inp.get(k)
        if isinstance(v, str) and v:
            v = v.replace("\n", " ")
            return f"{name}: {v[:160]}"
    return name


def to_local(ts: str):
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone()
    except Exception:
        return None


IDLE_MIN = 15   # a gap longer than this between messages counts as a break
BREAK_CREDIT = 2  # minutes credited after a break (reading / typing the next message)


def activity(stamps):
    """Active minutes per local date: gaps between messages up to IDLE_MIN count in full,
    longer gaps count as a break (BREAK_CREDIT minutes)."""
    by_day = {}
    stamps = sorted(stamps)
    for a, b in zip(stamps, stamps[1:]):
        gap = (b - a).total_seconds() / 60
        mins = gap if gap <= IDLE_MIN else BREAK_CREDIT
        day = b.strftime("%Y-%m-%d")
        by_day[day] = by_day.get(day, 0) + mins
    if stamps and not by_day:
        by_day[stamps[0].strftime("%Y-%m-%d")] = 1
    return {d: round(m, 1) for d, m in sorted(by_day.items())}


# Jira-style keys: letters-only project key + a number with 3+ digits and no leading zero (ABC-1234).
# This skips test-case ids like EX-012, codes like N1-03, and standards like ISO-8601 via the stop list.
TICKET_RE = re.compile(r"\b([A-Z]{2,10})-([1-9]\d{2,6})\b")
TICKET_STOP = {"SHA", "ISO", "UTF", "RFC", "CVE", "CWE", "GHSA", "IEEE", "TLS", "AES", "RSA", "GPT",
               "WIN", "HTTP", "UTC", "GMT", "IST", "PEP", "ECMA", "OAUTH", "ANSI", "IEC", "YYYY",
               "NODE", "PORT", "ES", "EC", "CP", "PR", "MD", "TH", "ID", "AM", "PM", "DD", "MM"}
# Optional: put your real Jira project keys (one per line, e.g. ABC) in tools/ticket-prefixes.txt
# to count only those.
_PREFIX_FILE = Path(__file__).resolve().parent / "ticket-prefixes.txt"
TICKET_ONLY = {l.strip().upper() for l in _PREFIX_FILE.read_text().splitlines() if l.strip() and not l.startswith("#")} \
    if _PREFIX_FILE.exists() else set()


def find_tickets(text: str):
    """Jira-style ticket keys (e.g. ABC-1234), most-mentioned first."""
    counts = {}
    for m in TICKET_RE.finditer(text):
        if m.group(1) in TICKET_STOP or (TICKET_ONLY and m.group(1) not in TICKET_ONLY):
            continue
        k = f"{m.group(1)}-{m.group(2)}"
        counts[k] = counts.get(k, 0) + 1
    return [k for k, _ in sorted(counts.items(), key=lambda kv: -kv[1])][:8]


# replies that are app/API notices, not Claude's own answer
NOISE_REPLY = re.compile(r"\s*(You've hit your|You have hit your|API Error|Credit balance|Prompt is too long|"
                         r"Request timed out|Claude AI usage limit|\[Request interrupted|No response requested)", re.I)


def outcome_line(reply: str) -> str:
    """First real sentence of Claude's last reply: usually what was done."""
    for line in reply.splitlines():
        line = re.sub(r"[*_`#>|]", "", line).strip(" -")
        if len(line) > 25 and not line.lower().startswith(("here", "```")):
            line = redact(line)
            return line if len(line) <= 220 else line[:217] + "..."
    return ""


def parse_transcript(path: Path):
    title = None
    cwd = ""
    first_ts = last_ts = None
    first_prompt = None
    models = set()
    blocks = []  # (role, text)
    stamps = []  # every message time, for active-time tracking
    files = set()  # files Claude edited or wrote
    session_id = path.stem
    if os.name == "nt" and len(str(path)) > 240 and not str(path).startswith("\\\\?\\"):
        path = Path("\\\\?\\" + str(path.resolve()))  # Windows long-path support
    with path.open(encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                e = json.loads(line)
            except Exception:
                continue
            t = e.get("type")
            if t == "custom-title" and e.get("customTitle"):
                title = e["customTitle"]
            elif t == "summary" and e.get("summary") and not title:
                title = e["summary"]
            if t not in ("user", "assistant") or e.get("isSidechain"):
                continue
            cwd = cwd or e.get("cwd") or ""  # folder the session started in = the project
            ts = to_local(e.get("timestamp", ""))
            if ts:
                first_ts = first_ts or ts
                last_ts = ts
                stamps.append(ts)
            msg = e.get("message") or {}
            if t == "assistant" and msg.get("model"):
                models.add(msg["model"])
            content = msg.get("content")
            if t == "user":
                if e.get("isMeta"):
                    continue
                texts = []
                if isinstance(content, str):
                    texts.append(content)
                elif isinstance(content, list):
                    for b in content:
                        if isinstance(b, dict) and b.get("type") == "text":
                            texts.append(b.get("text", ""))
                txt = strip_noise("\n".join(texts))
                if txt:
                    first_prompt = first_prompt or txt
                    blocks.append(("user", txt))
            else:
                if not isinstance(content, list):
                    continue
                for b in content:
                    if not isinstance(b, dict):
                        continue
                    if b.get("type") == "text" and b.get("text", "").strip():
                        blocks.append(("assistant", b["text"].strip()))
                    elif b.get("type") == "tool_use":
                        blocks.append(("tool", short_tool(b.get("name", "tool"), b.get("input"))))
                        inp = b.get("input") if isinstance(b.get("input"), dict) else {}
                        if b.get("name") in ("Edit", "Write", "MultiEdit", "NotebookEdit") and inp.get("file_path"):
                            files.add(str(inp["file_path"]).replace("\\", "/"))
    if not blocks:
        return None
    if not title:
        title = (first_prompt or "session").splitlines()[0][:90]
    texts = [title] + [t for r, t in blocks if r != "tool"]
    last_reply = next((t for r, t in reversed(blocks) if r == "assistant" and not NOISE_REPLY.match(t)), "")
    return {
        "activity": activity(stamps),
        "tickets": find_tickets("\n".join(texts)),
        "files": sorted(files),
        "outcome": outcome_line(last_reply),
        "id": session_id,
        "title": title,
        "project": project_name(cwd),
        "cwd": cwd,
        "start": first_ts,
        "end": last_ts,
        "models": sorted(models - {"<synthetic>"}),
        "blocks": blocks,
        "source": str(path),
    }


def render(s) -> str:
    start = s["start"].strftime("%Y-%m-%d %H:%M") if s["start"] else "?"
    end = s["end"].strftime("%Y-%m-%d %H:%M") if s["end"] else "?"
    out = [
        "---",
        f"title: {json.dumps(s['title'])}",
        f"project: {s['project']}",
        f"cwd: {json.dumps(s['cwd'])}",
        f"session_id: {s['id']}",
        f"start: {start}",
        f"end: {end}",
        f"models: {', '.join(s['models']) or '?'}",
        "---",
        "",
        f"# {s['title']}",
        "",
        f"**Project:** `{s['project']}` · **Folder:** `{s['cwd']}` · **{start} → {end}**",
        "",
        f"Resume in Claude Code: `claude --resume {s['id']}` (from the project folder)",
        "",
    ]
    pending_tools = []

    def flush_tools():
        if pending_tools:
            out.append("<details><summary>Tools used (%d)</summary>\n" % len(pending_tools))
            out.extend(f"- {redact(t)}" for t in pending_tools)
            out.append("\n</details>\n")
            pending_tools.clear()

    for role, text in s["blocks"]:
        if role == "tool":
            pending_tools.append(text)
            continue
        flush_tools()
        out.append("## 🧑 You" if role == "user" else "## 🤖 Claude")
        out.append("")
        out.append(redact(text))
        out.append("")
    flush_tools()
    return "\n".join(out)


def load_index():
    if INDEX_JSON.exists():
        try:
            return json.loads(INDEX_JSON.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def save_session(path: Path, index: dict) -> bool:
    s = parse_transcript(path)
    if not s:
        return False
    start = s["start"] or datetime.now().astimezone()
    month_dir = SESSIONS / start.strftime("%Y-%m")
    month_dir.mkdir(parents=True, exist_ok=True)
    old = index.get(s["id"], {}).get("file")
    fname = f"{start.strftime('%Y-%m-%d')}_{slug(s['project'], 30)}_{slug(s['title'], 40)}_{s['id'][:8]}.md"
    rel = f"{start.strftime('%Y-%m')}/{fname}"
    if old and old != rel and (SESSIONS / old).exists():
        (SESSIONS / old).unlink()  # title changed: replace our own older copy
    (SESSIONS / rel).write_text(render(s), encoding="utf-8")
    index[s["id"]] = {
        "file": rel,
        "title": s["title"],
        "project": s["project"],
        "cwd": s["cwd"],
        "start": start.strftime("%Y-%m-%d %H:%M"),
        "end": s["end"].strftime("%Y-%m-%d %H:%M") if s["end"] else "",
        "turns": sum(1 for r, _ in s["blocks"] if r == "user"),
        "active_by_day": s["activity"],
        "tickets": s["tickets"],
        "files": s["files"][:60],
        "outcome": s["outcome"],
    }
    return True


def write_sessions_md(index: dict):
    rows = sorted(index.values(), key=lambda r: r["start"], reverse=True)
    out = ["# All Claude sessions", "", "Auto-generated by `tools/brain_save.py`. Newest first.", ""]
    month = None
    for r in rows:
        m = r["start"][:7]
        if m != month:
            month = m
            out += ["", f"## {m}", "", "| Date | Project | Session | Turns |", "|---|---|---|---|"]
        title = r["title"].replace("|", "/")
        out.append(f"| {r['start']} | {r['project']} | [{title}](sessions/{r['file']}) | {r['turns']} |")
    (BRAIN / "SESSIONS.md").write_text("\n".join(out) + "\n", encoding="utf-8")

    by_proj = {}
    for r in rows:
        by_proj.setdefault(r["project"], []).append(r)
    out = ["# Sessions by project", "", "Auto-generated. Curated notes live in `projects/<name>.md`.", ""]
    for p in sorted(by_proj, key=str.lower):
        note = BRAIN / "projects" / f"{p}.md"
        link = f" · [notes](projects/{p}.md)" if note.exists() else ""
        out += [f"## {p} ({len(by_proj[p])}){link}", ""]
        out += [f"- {r['start'][:10]} [{r['title'].replace('|', '/')}](sessions/{r['file']})" for r in by_proj[p][:25]]
        if len(by_proj[p]) > 25:
            out.append(f"- …and {len(by_proj[p]) - 25} more in SESSIONS.md")
        out.append("")
    (BRAIN / "PROJECTS-INDEX.md").write_text("\n".join(out), encoding="utf-8")


def copy_if_changed(src: Path, dst: Path):
    if dst.exists() and dst.stat().st_size == src.stat().st_size and dst.stat().st_mtime >= src.stat().st_mtime:
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def mirror_memories():
    if not PROJECTS_DIR.exists():
        return
    for mem in PROJECTS_DIR.glob("*/memory"):
        for f in mem.glob("*.md"):
            copy_if_changed(f, BRAIN / "memory-mirror" / mem.parent.name / f.name)


def backup_config():
    dst = BRAIN / "config-backup"
    dst.mkdir(exist_ok=True)
    g = CLAUDE_HOME / "CLAUDE.md"
    if g.exists():
        copy_if_changed(g, dst / "global-CLAUDE.md")
    st = CLAUDE_HOME / "settings.json"
    if st.exists():
        try:
            data = json.loads(st.read_text(encoding="utf-8-sig"))
            for k in list((data.get("env") or {}).keys()):
                if SECRET_KEY_RE.search(k):
                    data["env"][k] = "[REDACTED - re-enter after restore]"
            (dst / "settings.redacted.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception:
            pass
    for name in ("keybindings.json",):
        p = CLAUDE_HOME / name
        if p.exists():
            copy_if_changed(p, dst / name)
    for sub in ("agents", "commands", "skills"):
        d = CLAUDE_HOME / sub
        if d.is_dir():
            for f in d.rglob("*"):
                if f.is_file() and f.suffix in (".md", ".json", ".py", ".sh", ".ps1", ".txt"):
                    copy_if_changed(f, dst / sub / f.relative_to(d))


def read_hook_input():
    try:
        raw = sys.stdin.read()
        return json.loads(raw) if raw.strip() else {}
    except Exception:
        return {}


def mode_stop():
    data = read_hook_input()
    index = load_index()
    tp = data.get("transcript_path")
    if tp and Path(tp).exists():
        save_session(Path(tp), index)
    INDEX_JSON.parent.mkdir(parents=True, exist_ok=True)
    INDEX_JSON.write_text(json.dumps(index, indent=1), encoding="utf-8")
    write_sessions_md(index)
    mirror_memories()
    backup_config()
    build_dashboard()


def build_dashboard():
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import brain_view
        brain_view.build()
    except Exception as ex:
        print(f"dashboard skipped: {ex}", file=sys.stderr)


def mode_backfill():
    index = load_index()
    n = 0
    for f in PROJECTS_DIR.glob("*/*.jsonl"):
        try:
            if save_session(f, index):
                n += 1
        except Exception as ex:
            print(f"skip {f.name}: {ex}", file=sys.stderr)
    INDEX_JSON.parent.mkdir(parents=True, exist_ok=True)
    INDEX_JSON.write_text(json.dumps(index, indent=1), encoding="utf-8")
    write_sessions_md(index)
    mirror_memories()
    backup_config()
    build_dashboard()
    print(f"Imported {n} sessions into {SESSIONS}")


def clip(p: Path, n: int) -> str:
    if not p.exists():
        return ""
    t = p.read_text(encoding="utf-8", errors="replace").strip()
    return t if len(t) <= n else t[:n] + "\n…(truncated, read the file for more)"


def mode_start():
    data = read_hook_input()
    proj = project_name(data.get("cwd") or os.getcwd())
    parts = [
        f"CLAUDE BRAIN is at {BRAIN} (the user's permanent, model-independent memory). "
        f"Search it (Grep over {BRAIN}) when past work, decisions or preferences could help; "
        f"SESSIONS.md and PROJECTS-INDEX.md list every past session. Save durable learnings there "
        f"as described in {BRAIN / 'CLAUDE.md'}."
    ]
    me = clip(BRAIN / "profile" / "me.md", 2500)
    if me:
        parts.append("## From brain: profile/me.md\n" + me)
    pn = clip(BRAIN / "projects" / f"{proj}.md", 3500)
    if pn:
        parts.append(f"## From brain: projects/{proj}.md\n" + pn)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "\n\n".join(parts)}}))


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "stop"
    try:
        {"stop": mode_stop, "start": mode_start, "backfill": mode_backfill}[mode]()
    except Exception as ex:  # never break a Claude session because of the brain
        print(f"brain_save {mode} error: {ex}", file=sys.stderr)
        sys.exit(0)
