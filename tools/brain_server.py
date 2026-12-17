"""Claude Brain graph website - http://127.0.0.1:4444

Local only: binds to 127.0.0.1, so nobody else on the network (or in the org) can open it.

  python tools/brain_server.py [port]      (or: brain graph)

Routes
  /                 the graph page (tools/graph.html)
  /api/graph        the brain as a tree of nodes (rebuilt on every request, always fresh)
  /api/file?path=   a markdown file from inside the brain (read-only)
"""
import json
import re
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

TOOLS = Path(__file__).resolve().parent
BRAIN = TOOLS.parent
sys.path.insert(0, str(TOOLS))
import brain_view  # noqa: E402  (reuses its data collection)


def build_graph():
    data = brain_view.collect()
    nodes = []

    def add(id_, label, type_, parent=None, **extra):
        nodes.append({"id": id_, "label": label, "type": type_, "parent": parent, **extra})
        return id_

    root = add("root", "My Brain", "root", brain=data["brain"], generated=data["generated"],
               counts={"sessions": len(data["sessions"]), "projects": len(data["projects"]), "notes": len(data["notes"])})

    by_kind = {}
    for n in data["notes"]:
        by_kind.setdefault(n["kind"], []).append(n)

    groups = [("Profile", "Profile"), ("Knowledge", "Knowledge"), ("Decision", "Decisions"),
              ("Prompt", "Prompts"), ("Inbox", "Inbox")]
    for kind, label in groups:
        items = by_kind.get(kind, [])
        g = add(f"g:{label}", f"{label} ({len(items)})", "group", root, kind=label)
        for n in items:
            add(f"f:{n['file']}", n["title"], "note", g, file=n["file"], modified=n["modified"])

    sess_by_proj = {}
    for s in data["sessions"]:
        sess_by_proj.setdefault(s["project"], []).append(s)

    pg = add("g:Projects", f"Projects ({len(data['projects'])})", "group", root, kind="Projects")
    for p in data["projects"]:
        pid = add(f"p:{p['name']}", p["name"], "project", pg, cwd=p["cwd"], count=p["count"],
                  turns=p["turns"], first=p["first"], last=p["last"], note=p["note"])
        if p["note"]:
            add(f"f:{p['note']}", "Project note", "note", pid, file=p["note"])
        if p["memory"]:
            mg = add(f"m:{p['name']}", f"Memories ({len(p['memory'])})", "group", pid, kind="Memories")
            for m in p["memory"]:
                add(f"f:{m['file']}", m["title"], "memory", mg, file=m["file"])
        ss = sess_by_proj.get(p["name"], [])
        if ss:
            sg = add(f"s:{p['name']}", f"Sessions ({len(ss)})", "group", pid, kind="Sessions")
            for s in ss:
                add(f"f:sessions/{s['file']}", s["title"], "session", sg, file=f"sessions/{s['file']}",
                    date=s["start"], turns=s.get("turns", 0), sid=s["id"])
    return {"brain": data["brain"], "generated": data["generated"], "nodes": nodes}


def safe_file(rel: str):
    if not rel or not rel.endswith(".md"):
        return None
    p = (BRAIN / rel).resolve()
    try:
        p.relative_to(BRAIN)
    except ValueError:
        return None
    return p if p.is_file() else None


class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, ctype):
        b = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urlparse(self.path)
        try:
            if u.path in ("/", "/index.html"):
                self.send(200, (TOOLS / "graph.html").read_text(encoding="utf-8"), "text/html; charset=utf-8")
            elif u.path == "/api/graph":
                self.send(200, json.dumps(build_graph(), ensure_ascii=False), "application/json; charset=utf-8")
            elif u.path == "/api/file":
                rel = parse_qs(u.query).get("path", [""])[0]
                p = safe_file(rel)
                if not p:
                    self.send(404, "not found", "text/plain")
                else:
                    self.send(200, p.read_text(encoding="utf-8", errors="replace"), "text/plain; charset=utf-8")
            elif u.path == "/favicon.ico":
                self.send(204, b"", "image/x-icon")
            else:
                self.send(404, "not found", "text/plain")
        except Exception as ex:
            self.send(500, f"error: {ex}", "text/plain")

    def log_message(self, *args):
        pass  # quiet


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 4444
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}"
    print(f"My Brain graph running at {url}  (local only, Ctrl+C to stop)", flush=True)
    if "--no-browser" not in sys.argv:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
