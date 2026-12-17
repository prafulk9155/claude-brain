"""Work report + timesheet from the Claude Brain's saved sessions.

  python tools/brain_report.py [period] [--repo NAME] [--scope office|personal|all] [--stdout]

period: today | yesterday | week (Mon..today, default) | lastweek | month | lastmonth
        | 7d | 30d (last N days) | 2026-12-08 | 2026-12-01..2026-12-11

Time is *active time with Claude*: gaps of up to 15 minutes between messages count in full,
longer gaps count as a break (2 minutes). Work done outside Claude is not counted.
Writes reports/<period>.md and prints it.
"""
import argparse
import json
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

BRAIN = Path(__file__).resolve().parent.parent
INDEX = BRAIN / "sessions" / "index.json"
REPORTS = BRAIN / "reports"


def _office_root() -> str:
    """Repos under this folder count as office work (--scope office). Set "office_root" in
    tools/brain.config.json; empty means there is no office/personal split."""
    cfg = Path(__file__).resolve().parent / "brain.config.json"
    try:
        return (json.loads(cfg.read_text(encoding="utf-8")).get("office_root") or "").lower()
    except Exception:
        return ""


OFFICE_ROOT = _office_root()


def parse_period(p: str):
    t = date.today()
    monday = t - timedelta(days=t.weekday())
    if p == "today":
        return t, t, f"{t}"
    if p == "yesterday":
        y = t - timedelta(days=1)
        return y, y, f"{y}"
    if p == "week":
        return monday, t, f"{t.isocalendar()[0]}-W{t.isocalendar()[1]:02d}"
    if p == "lastweek":
        s = monday - timedelta(days=7)
        return s, s + timedelta(days=6), f"{s.isocalendar()[0]}-W{s.isocalendar()[1]:02d}"
    if p == "month":
        return t.replace(day=1), t, t.strftime("%Y-%m")
    if p == "lastmonth":
        e = t.replace(day=1) - timedelta(days=1)
        return e.replace(day=1), e, e.strftime("%Y-%m")
    m = re.fullmatch(r"(\d+)d", p)
    if m:
        return t - timedelta(days=int(m.group(1)) - 1), t, f"last-{m.group(1)}-days_{t}"
    m = re.fullmatch(r"(\d{4}-\d{2}-\d{2})(?:\.\.(\d{4}-\d{2}-\d{2}))?", p)
    if m:
        a = date.fromisoformat(m.group(1))
        b = date.fromisoformat(m.group(2)) if m.group(2) else a
        a, b = min(a, b), max(a, b)
        return a, b, f"{a}" if a == b else f"{a}_to_{b}"
    raise SystemExit(f"Unknown period '{p}'. Use today, yesterday, week, lastweek, month, lastmonth, 7d, "
                     f"30d, 2026-12-08 or 2026-12-01..2026-12-11")


def hm(minutes: float) -> str:
    m = int(round(minutes))
    return f"{m // 60}h {m % 60:02d}m" if m >= 60 else f"{m}m"


def day_label(d: str) -> str:
    return datetime.strptime(d, "%Y-%m-%d").strftime("%a %Y-%m-%d")


def short_path(f: str, cwd: str) -> str:
    c = (cwd or "").replace("\\", "/").rstrip("/")
    if c and f.lower().startswith(c.lower() + "/"):
        return f[len(c) + 1:]
    return f


def build(start: date, end: date, label: str, repo: str = "", scope: str = "all"):
    idx = json.loads(INDEX.read_text(encoding="utf-8"))
    s_iso, e_iso = start.isoformat(), end.isoformat()
    rows = []
    for sid, v in idx.items():
        if repo and v["project"].lower() != repo.lower():
            continue
        office = bool(OFFICE_ROOT) and (v.get("cwd") or "").lower().startswith(OFFICE_ROOT)
        if (scope == "office" and not office) or (scope == "personal" and office):
            continue
        days = {d: m for d, m in (v.get("active_by_day") or {}).items() if s_iso <= d <= e_iso}
        if not days and not (s_iso <= v["start"][:10] <= e_iso):
            continue
        rows.append({**v, "id": sid, "days": days, "mins": sum(days.values())})
    rows.sort(key=lambda r: r["start"])

    total = sum(r["mins"] for r in rows)
    repos = {}
    for r in rows:
        repos.setdefault(r["project"], []).append(r)
    repo_order = sorted(repos, key=lambda p: -sum(r["mins"] for r in repos[p]))
    tickets = {}
    for r in rows:
        if r.get("tickets"):
            t = tickets.setdefault(r["tickets"][0], {"mins": 0, "repos": set(), "sessions": 0, "titles": []})
            t["mins"] += r["mins"]; t["repos"].add(r["project"]); t["sessions"] += 1; t["titles"].append(r["title"])

    span = day_label(s_iso) if start == end else f"{day_label(s_iso)} → {day_label(e_iso)}"
    scope_txt = {"office": " · office repos only", "personal": " · personal repos only"}.get(scope, "")
    out = [f"# Work report · {span}{' · ' + repo if repo else ''}{scope_txt}", ""]
    if not rows:
        out += ["_No Claude sessions in this period._", ""]
        return "\n".join(out), label
    out += [f"**Active time:** {hm(total)} · **Sessions:** {len(rows)} · **Repos:** {len(repos)}"
            + (f" · **Tickets:** {', '.join(sorted(tickets))}" if tickets else ""), "",
            "_Time = active time with Claude: gaps of up to 15 min between messages count, longer gaps count as "
            "breaks. Work outside Claude (meetings, reviews, manual coding) is not included._", ""]

    # ---- stand-up: short, paste-ready ----
    out += ["## Stand-up summary (paste-ready)", ""]
    for p in repo_order:
        rs = repos[p]
        items, seen = [], set()
        for r in sorted(rs, key=lambda r: -r["mins"]):
            tk = r["tickets"][0] if r.get("tickets") else ""
            key = (tk + " " if tk and tk not in r["title"] else "") + r["title"]
            if key.lower() in seen:
                continue
            seen.add(key.lower()); items.append(key)
        out.append(f"- **{p}** ({hm(sum(r['mins'] for r in rs))}): " + "; ".join(items[:8])
                   + (f"; +{len(items) - 8} more" if len(items) > 8 else ""))
    out.append("")

    # ---- timesheet: day x repo ----
    out += ["## Timesheet", "", "| Date | Repo | Time | Tickets |", "|---|---|---:|---|"]
    all_days = sorted({d for r in rows for d in r["days"]})
    for d in all_days:
        per = {}
        for r in rows:
            if d in r["days"]:
                x = per.setdefault(r["project"], {"mins": 0, "t": []})
                x["mins"] += r["days"][d]
                x["t"] += [t for t in r.get("tickets", [])[:2] if t not in x["t"]]
        first = True
        for p, x in sorted(per.items(), key=lambda kv: -kv[1]["mins"]):
            out.append(f"| {day_label(d) if first else ''} | {p} | {hm(x['mins'])} | {', '.join(x['t'])} |")
            first = False
        out.append(f"| | **Day total** | **{hm(sum(x['mins'] for x in per.values()))}** | |")
    out += [f"| | **Total** | **{hm(total)}** | |", ""]

    out += ["### Time by repo", "", "| Repo | Time | Sessions |", "|---|---:|---:|"]
    out += [f"| {p} | {hm(sum(r['mins'] for r in repos[p]))} | {len(repos[p])} |" for p in repo_order]
    out.append("")

    if tickets:
        out += ["### Time by ticket", "", "_Each session's time goes to the ticket it mentions most._", "",
                "| Ticket | Time | Sessions | Repos |", "|---|---:|---:|---|"]
        for k, t in sorted(tickets.items(), key=lambda kv: -kv[1]["mins"]):
            out.append(f"| {k} | {hm(t['mins'])} | {t['sessions']} | {', '.join(sorted(t['repos']))} |")
        out.append("")

    # ---- detail ----
    out += ["## Details by repo", ""]
    for p in repo_order:
        rs = repos[p]
        out += [f"### {p} · {hm(sum(r['mins'] for r in rs))}", ""]
        for r in rs:
            tk = f" · {', '.join(r['tickets'][:3])}" if r.get("tickets") else ""
            out.append(f"- **{r['start'][5:16]}** · [{r['title']}](../sessions/{r['file']}) · {hm(r['mins'])}{tk}")
            if r.get("outcome"):
                out.append(f"  - {r['outcome']}")
        files = {}
        for r in rs:
            for f in r.get("files", []):
                sp = short_path(f, r.get("cwd", ""))
                files[sp] = files.get(sp, 0) + 1
        if files:
            top = sorted(files, key=lambda f: -files[f])[:12]
            out.append(f"- _Files changed ({len(files)}):_ " + ", ".join(f"`{f}`" for f in top)
                       + (f" +{len(files) - 12} more" if len(files) > 12 else ""))
        out.append("")
    return "\n".join(out), label


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("period", nargs="?", default="week")
    ap.add_argument("--repo", default="")
    ap.add_argument("--scope", choices=["all", "office", "personal"], default="all")
    ap.add_argument("--stdout", action="store_true", help="print only, don't write a file")
    a = ap.parse_args()
    start, end, label = parse_period(a.period.lower())
    text, label = build(start, end, label, a.repo, a.scope)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    if not a.stdout:
        REPORTS.mkdir(exist_ok=True)
        suffix = (f"_{a.repo}" if a.repo else "") + (f"_{a.scope}" if a.scope != "all" else "")
        path = REPORTS / f"{label}{suffix}.md"
        path.write_text(text + "\n", encoding="utf-8")
        print(text)
        print(f"\nSaved: {path}")
    else:
        print(text)


if __name__ == "__main__":
    main()
