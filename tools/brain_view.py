"""Builds brain-dashboard.html: a visual, searchable view of the whole Claude Brain.

Run:  python tools/brain_view.py      (or `brain view`)
Also rebuilt automatically by brain_save.py after every session.
"""
import json
import re
from datetime import datetime, timedelta
from pathlib import Path

BRAIN = Path(__file__).resolve().parent.parent
OUT = BRAIN / "brain-dashboard.html"


def first_heading(p: Path) -> str:
    try:
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("# "):
                return line[2:].strip()
            m = re.match(r"description:\s*\"?(.*?)\"?$", line)
            if m:
                return m.group(1)
    except Exception:
        pass
    return p.stem


def rel(p: Path) -> str:
    return p.relative_to(BRAIN).as_posix()


def sanitize(cwd: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "-", cwd).lower()


def collect():
    idx_file = BRAIN / "sessions" / "index.json"
    idx = json.loads(idx_file.read_text(encoding="utf-8")) if idx_file.exists() else {}
    sessions = sorted(
        ({"id": k, **v} for k, v in idx.items()), key=lambda s: s["start"], reverse=True
    )

    mirrors = {}
    mm = BRAIN / "memory-mirror"
    if mm.exists():
        for d in mm.iterdir():
            if d.is_dir():
                mirrors[d.name.lower()] = [
                    {"title": first_heading(f), "file": rel(f)}
                    for f in sorted(d.glob("*.md")) if f.name != "MEMORY.md"
                ]

    projects = {}
    for s in sessions:
        p = projects.setdefault(s["project"], {
            "name": s["project"], "count": 0, "turns": 0, "last": s["start"], "first": s["start"],
            "cwds": set(),
        })
        p["count"] += 1
        p["turns"] += s.get("turns", 0)
        p["first"] = min(p["first"], s["start"])
        p["last"] = max(p["last"], s["start"])
        if s.get("cwd"):
            p["cwds"].add(s["cwd"])
    for p in projects.values():
        p["cwds"] = sorted(p["cwds"])
        p["cwd"] = p["cwds"][0] if p["cwds"] else ""
        note = BRAIN / "projects" / f"{p['name']}.md"
        p["note"] = rel(note) if note.exists() else ""
        p["memory"] = []
        for c in p["cwds"]:
            p["memory"] += mirrors.get(sanitize(c), [])

    notes = []
    for folder, label in (("profile", "Profile"), ("projects", "Project note"), ("knowledge", "Knowledge"),
                          ("decisions", "Decision"), ("prompts", "Prompt"), ("inbox", "Inbox")):
        d = BRAIN / folder
        if not d.exists():
            continue
        for f in sorted(d.rglob("*.md")):
            if f.name.startswith("_"):
                continue
            notes.append({"kind": label, "title": first_heading(f), "file": rel(f),
                          "modified": datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M")})

    # sessions per ISO week (Monday start), last 26 weeks, zero-filled
    weeks = {}
    for s in sessions:
        try:
            d = datetime.strptime(s["start"][:10], "%Y-%m-%d")
        except ValueError:
            continue
        monday = (d - timedelta(days=d.weekday())).strftime("%Y-%m-%d")
        weeks[monday] = weeks.get(monday, 0) + 1
    today = datetime.now()
    this_monday = today - timedelta(days=today.weekday())
    series = []
    for i in range(25, -1, -1):
        wk = (this_monday - timedelta(weeks=i)).strftime("%Y-%m-%d")
        series.append({"week": wk, "count": weeks.get(wk, 0)})

    return {
        "brain": str(BRAIN),
        "generated": today.strftime("%Y-%m-%d %H:%M"),
        "sessions": sessions,
        "projects": sorted(projects.values(), key=lambda p: p["last"], reverse=True),
        "notes": notes,
        "weeks": series,
    }


HTML = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Claude Brain</title>
<style>
.viz-root{color-scheme:light;--surface-0:#f6f6f4;--surface-1:#ffffff;--border:#e3e3df;--grid:#ececea;
--text-primary:#191919;--text-secondary:#666666;--series-1:#257de0;--accent-bg:#eaf2fc;--chip:#f0f0ec}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme="light"])) .viz-root{color-scheme:dark;
--surface-0:#121212;--surface-1:#191919;--border:#2e2e2e;--grid:#262626;--text-primary:#efefef;--text-secondary:#9c9c9c;
--series-1:#338ced;--accent-bg:#16263a;--chip:#242424}}
:root[data-theme="dark"] .viz-root{color-scheme:dark;--surface-0:#121212;--surface-1:#191919;--border:#2e2e2e;--grid:#262626;
--text-primary:#efefef;--text-secondary:#9c9c9c;--series-1:#338ced;--accent-bg:#16263a;--chip:#242424}
*{box-sizing:border-box}
body{margin:0}
.viz-root{font:14px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif;background:var(--surface-0);color:var(--text-primary);min-height:100vh;padding:24px 28px 60px}
a{color:var(--series-1);text-decoration:none}a:hover{text-decoration:underline}
h1{font-size:22px;margin:0}h2{font-size:15px;margin:0 0 12px}
.sub{color:var(--text-secondary);font-size:12.5px}
header{display:flex;justify-content:space-between;align-items:flex-end;gap:16px;margin-bottom:18px;flex-wrap:wrap}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-bottom:18px}
.tile,.card,.panel{background:var(--surface-1);border:1px solid var(--border);border-radius:10px}
.tile{padding:12px 14px}.tile .v{font-size:26px;font-weight:600;font-variant-numeric:tabular-nums}.tile .l{color:var(--text-secondary);font-size:12px}
.panel{padding:16px;margin-bottom:18px}
.filters{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:18px;position:sticky;top:0;z-index:5;background:var(--surface-0);padding:8px 0}
input,select,button{font:inherit;color:var(--text-primary);background:var(--surface-1);border:1px solid var(--border);border-radius:8px;padding:7px 10px}
input[type=search]{flex:1;min-width:220px}
button{cursor:pointer}button:hover{background:var(--chip)}
.btn-sm{font-size:12px;padding:4px 8px}
#chart{position:relative}#chart svg{display:block;width:100%;height:170px}
.tip{position:absolute;pointer-events:none;background:var(--surface-1);border:1px solid var(--border);border-radius:6px;padding:5px 8px;font-size:12px;box-shadow:0 2px 8px rgba(0,0,0,.12);white-space:nowrap;display:none}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:12px}
.card{padding:14px;display:flex;flex-direction:column;gap:8px}
.card.sel{outline:2px solid var(--series-1)}
.card h3{margin:0;font-size:14.5px;display:flex;justify-content:space-between;gap:8px}
.card .path{font-family:ui-monospace,Consolas,monospace;font-size:11.5px;color:var(--text-secondary);word-break:break-all}
.bar{height:6px;background:var(--grid);border-radius:4px;overflow:hidden}.bar>i{display:block;height:100%;background:var(--series-1);border-radius:4px}
.row{display:flex;gap:6px;flex-wrap:wrap;align-items:center}
.chip{background:var(--chip);border-radius:20px;padding:2px 8px;font-size:11.5px;color:var(--text-secondary)}
table{width:100%;border-collapse:collapse}
th,td{text-align:left;padding:7px 8px;border-bottom:1px solid var(--grid);vertical-align:top}
th{color:var(--text-secondary);font-weight:500;font-size:12px}
td.num{text-align:right;font-variant-numeric:tabular-nums}
td.date{white-space:nowrap;color:var(--text-secondary);font-variant-numeric:tabular-nums}
details summary{cursor:pointer;color:var(--text-secondary);font-size:12.5px}
.toast{position:fixed;bottom:20px;left:50%;transform:translateX(-50%);background:var(--text-primary);color:var(--surface-1);padding:8px 14px;border-radius:8px;display:none;font-size:13px}
.empty{color:var(--text-secondary);padding:10px 0}
</style></head>
<body><div class="viz-root">
<header>
  <div><h1>🧠 Claude Brain</h1>
  <div class="sub">__BRAIN__ · built __GEN__ · rebuilt after every Claude session · run <code>brain view</code> to refresh</div></div>
  <button id="theme" class="btn-sm">Toggle theme</button>
</header>

<div class="tiles" id="tiles"></div>

<div class="filters">
  <input type="search" id="q" placeholder="Search sessions, projects and notes…">
  <select id="proj"><option value="">All projects</option></select>
  <button id="clear">Clear</button>
</div>

<div class="panel">
  <h2>Claude sessions per week, last 26 weeks</h2>
  <div id="chart"><div class="tip" id="tip"></div></div>
  <details><summary>Show as table</summary><table id="weekTable"><thead><tr><th>Week starting</th><th style="text-align:right">Sessions</th></tr></thead><tbody></tbody></table></details>
</div>

<div class="panel">
  <h2>Projects <span class="sub">· “Copy prompt” gives you a ready-made request for Claude: open that project’s folder in Claude Code and paste it</span></h2>
  <div class="grid" id="projects"></div>
</div>

<div class="panel">
  <h2>Notes <span class="sub" id="notesCount"></span></h2>
  <table id="notes"><thead><tr><th>Kind</th><th>Note</th><th>Updated</th></tr></thead><tbody></tbody></table>
</div>

<div class="panel">
  <h2>Sessions <span class="sub" id="sessCount"></span></h2>
  <table id="sessions"><thead><tr><th>Date</th><th>Project</th><th>Session</th><th style="text-align:right">Turns</th></tr></thead><tbody></tbody></table>
</div>
<div class="toast" id="toast">Copied, paste it into Claude</div>
</div>
<script>
const D = __DATA__;
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const link = (file, text) => `<a href="${encodeURI(file)}" target="_blank">${esc(text)}</a>`;

// theme toggle (wins over OS setting both ways)
$('#theme').onclick = () => {
  const r = document.documentElement, dark = r.dataset.theme ? r.dataset.theme === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
  r.dataset.theme = dark ? 'light' : 'dark'; drawChart();
};

// tiles
const last = D.sessions[0];
$('#tiles').innerHTML = [
  [D.sessions.length, 'sessions saved'], [D.projects.length, 'projects'],
  [D.projects.filter(p => p.note).length, 'projects with notes'], [D.notes.length, 'notes'],
  [last ? last.start.slice(0, 10) : '–', 'latest session']
].map(([v, l]) => `<div class="tile"><div class="v">${esc(v)}</div><div class="l">${l}</div></div>`).join('');

// project select
D.projects.forEach(p => $('#proj').insertAdjacentHTML('beforeend', `<option>${esc(p.name)}</option>`));

// prompts
const prompts = p => ({
  update: `Using my Claude Brain (${D.brain}), read the recent sessions for the project "${p.name}" (listed in PROJECTS-INDEX.md) and its memory, then create or update projects/${p.name}.md: paths, stack, how to run, deploy, gotchas, what is done and what is open. Keep it short and factual, no secrets.`,
  fix: `Project "${p.name}" (folder: ${p.cwd}). Check my Claude Brain (${D.brain}) note projects/${p.name}.md and the latest sessions for this project, tell me what is still open or broken, and propose the fix. Don't edit until I say so.`,
  resume: `Continue where I left off in "${p.name}". Read projects/${p.name}.md and the most recent session for it in my Claude Brain (${D.brain}), summarise where things stand, and list the next steps.`
});
function copy(text) {
  navigator.clipboard.writeText(text).then(() => { const t = $('#toast'); t.style.display = 'block'; setTimeout(() => t.style.display = 'none', 1600); });
}

// chart: one series -> no legend; hover tooltip; table view above
function drawChart() {
  const host = $('#chart'), W = host.clientWidth || 800, H = 170, m = {t: 14, r: 8, b: 24, l: 30};
  const data = D.weeks, max = Math.max(1, ...data.map(d => d.count));
  const step = Math.ceil(max / 4), top = step * 4;
  const iw = W - m.l - m.r, ih = H - m.t - m.b, bw = iw / data.length, gap = 2;
  const y = v => m.t + ih - (v / top) * ih;
  let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Sessions per week">`;
  for (let v = 0; v <= top; v += step)
    s += `<line x1="${m.l}" x2="${W - m.r}" y1="${y(v)}" y2="${y(v)}" stroke="var(--grid)"/><text x="${m.l - 6}" y="${y(v) + 4}" font-size="11" text-anchor="end" fill="var(--text-secondary)">${v}</text>`;
  data.forEach((d, i) => {
    const x = m.l + i * bw + gap / 2, w = Math.max(1, bw - gap), h = y(0) - y(d.count), r = Math.min(4, w / 2, h);
    if (d.count) s += `<path d="M${x},${y(0)} V${y(d.count) + r} Q${x},${y(d.count)} ${x + r},${y(d.count)} H${x + w - r} Q${x + w},${y(d.count)} ${x + w},${y(d.count) + r} V${y(0)} Z" fill="var(--series-1)"/>`;
    s += `<rect class="hit" data-i="${i}" x="${m.l + i * bw}" y="${m.t}" width="${bw}" height="${ih}" fill="transparent"/>`;
    if (i % 4 === 0) s += `<text x="${x + w / 2}" y="${H - 6}" font-size="11" text-anchor="middle" fill="var(--text-secondary)">${d.week.slice(5)}</text>`;
  });
  s += `<line x1="${m.l}" x2="${W - m.r}" y1="${y(0)}" y2="${y(0)}" stroke="var(--text-secondary)" stroke-width="1"/></svg>`;
  host.querySelector('svg')?.remove(); host.insertAdjacentHTML('afterbegin', s);
  const tip = $('#tip');
  host.querySelectorAll('.hit').forEach(el => {
    el.onmousemove = e => { const d = data[+el.dataset.i], b = host.getBoundingClientRect();
      tip.innerHTML = `<b>${d.count}</b> session${d.count === 1 ? '' : 's'} · week of ${d.week}`; tip.style.display = 'block';
      tip.style.left = Math.min(e.clientX - b.left + 12, b.width - 180) + 'px'; tip.style.top = (e.clientY - b.top - 30) + 'px'; };
    el.onmouseleave = () => tip.style.display = 'none';
  });
}
$('#weekTable tbody').innerHTML = D.weeks.slice().reverse().map(w => `<tr><td>${w.week}</td><td class="num">${w.count}</td></tr>`).join('');
addEventListener('resize', drawChart);

function render() {
  const q = $('#q').value.trim().toLowerCase(), pf = $('#proj').value;
  const hit = (...xs) => !q || xs.some(x => String(x ?? '').toLowerCase().includes(q));
  const maxCount = Math.max(1, ...D.projects.map(p => p.count));

  const projs = D.projects.filter(p => (!pf || p.name === pf) && hit(p.name, p.cwd, ...p.memory.map(m => m.title)));
  $('#projects').innerHTML = projs.map(p => `
    <div class="card ${pf === p.name ? 'sel' : ''}">
      <h3><span>${esc(p.name)}</span><span class="sub">${p.count} session${p.count === 1 ? '' : 's'}</span></h3>
      <div class="bar" title="${p.count} sessions"><i style="width:${(p.count / maxCount * 100).toFixed(1)}%"></i></div>
      <div class="path">${esc(p.cwd)}</div>
      <div class="sub">${p.first.slice(0, 10)} → ${p.last.slice(0, 10)} · ${p.turns} turns</div>
      <div class="row">
        ${p.note ? link(p.note, '📄 Project note') : '<span class="chip">no note yet</span>'}
        ${p.memory.length ? `<details><summary>🧩 ${p.memory.length} memories</summary>${p.memory.map(m => '<div>' + link(m.file, m.title) + '</div>').join('')}</details>` : ''}
      </div>
      <div class="row">
        <button class="btn-sm" data-act="filter" data-p="${esc(p.name)}">Show sessions</button>
        <button class="btn-sm" data-act="update" data-p="${esc(p.name)}">Copy prompt: update notes</button>
        <button class="btn-sm" data-act="fix" data-p="${esc(p.name)}">Copy prompt: find open issues</button>
        <button class="btn-sm" data-act="resume" data-p="${esc(p.name)}">Copy prompt: continue</button>
      </div>
    </div>`).join('') || '<div class="empty">No matching projects.</div>';

  const notes = D.notes.filter(n => (!pf || n.file.includes(pf)) && hit(n.title, n.file, n.kind));
  $('#notesCount').textContent = `· ${notes.length}`;
  $('#notes tbody').innerHTML = notes.map(n => `<tr><td><span class="chip">${n.kind}</span></td><td>${link(n.file, n.title)}<div class="sub">${esc(n.file)}</div></td><td class="date">${n.modified}</td></tr>`).join('')
    || '<tr><td colspan="3" class="empty">No notes match. Claude adds project notes, knowledge and decisions as you work; <code>brain note "…"</code> adds to the inbox.</td></tr>';

  const sess = D.sessions.filter(s => (!pf || s.project === pf) && hit(s.title, s.project, s.cwd));
  $('#sessCount').textContent = `· ${sess.length}${sess.length > 300 ? ' (showing 300)' : ''}`;
  $('#sessions tbody').innerHTML = sess.slice(0, 300).map(s => `<tr><td class="date">${s.start}</td><td>${esc(s.project)}</td><td>${link('sessions/' + s.file, s.title)}</td><td class="num">${s.turns}</td></tr>`).join('')
    || '<tr><td colspan="4" class="empty">No matching sessions.</td></tr>';
}
document.addEventListener('click', e => {
  const b = e.target.closest('button[data-act]'); if (!b) return;
  const p = D.projects.find(x => x.name === b.dataset.p);
  if (b.dataset.act === 'filter') { $('#proj').value = p.name; render(); $('#sessions').scrollIntoView({behavior: 'smooth'}); }
  else copy(prompts(p)[b.dataset.act]);
});
$('#q').oninput = render; $('#proj').onchange = render;
$('#clear').onclick = () => { $('#q').value = ''; $('#proj').value = ''; render(); };
drawChart(); render();
</script></body></html>"""


def build() -> Path:
    data = collect()
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    html = (HTML.replace("__DATA__", blob)
            .replace("__BRAIN__", data["brain"])
            .replace("__GEN__", data["generated"]))
    OUT.write_text(html, encoding="utf-8")
    return OUT


if __name__ == "__main__":
    print(build())
