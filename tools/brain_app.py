"""Claude Brain app: a lightweight desktop app for Windows, macOS and Linux.

No install, no dependencies: Python 3.8+ standard library only. It runs a small local server
(127.0.0.1 only) and opens it in its own app window (Edge / Chrome / Chromium / Brave in "app" mode:
no tabs, no address bar). With none of those, it opens in your default browser.
The server stops by itself a little while after you close the window.

  python tools/brain_app.py                    open the app (or bring up a window if it is running)
  python tools/brain_app.py --install-shortcut add "Claude Brain" to the Start menu / Applications / app menu
  python tools/brain_app.py --remove-shortcut  remove that shortcut
  python tools/brain_app.py --browser          open in the default browser instead of an app window
  python tools/brain_app.py --port 4445        port (default 4445; the graph alone uses 4444)

Also: `brain app` from any terminal.
Set BRAIN_APP_BROWSER to a browser executable to choose the app window's browser.
"""
import json
import os
import secrets
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import URLError
from urllib.parse import parse_qs, urlparse
from urllib.request import urlopen

# pythonw (Windows, no console) has no stdout/stderr: give it a sink so prints never crash.
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

TOOLS = Path(__file__).resolve().parent
BRAIN = TOOLS.parent
sys.path.insert(0, str(TOOLS))
import brain_server  # noqa: E402  (graph data + safe file lookup)
import brain_view  # noqa: E402  (sessions / projects / notes collection)

IS_WIN, IS_MAC = os.name == "nt", sys.platform == "darwin"
APP_NAME = "Claude Brain"
APP_ID = "claude-brain"
DEFAULT_PORT = 4445
TOKEN = secrets.token_urlsafe(24)
EDITABLE = ("profile", "projects", "knowledge", "decisions", "prompts", "inbox")  # hand-written notes only
SEARCH_DIRS = ["profile", "projects", "knowledge", "decisions", "prompts", "inbox", "memory-mirror", "reports"]

# ---- lifetime: stop when the window has gone away -------------------------------------------------
# The page pings every 20 s. Browsers slow timers in hidden/minimised windows to about 1 per minute,
# so the server waits 3 minutes without a ping before it stops; closing the window sends "bye",
# which stops it after a few seconds unless a new ping arrives (a reload sends bye then ping).
IDLE_LIMIT, BYE_GRACE, FIRST_PING_LIMIT = 180, 6, 120
_last_ping = None
_bye_at = None
_started = time.time()


def reaper(srv):
    while True:
        time.sleep(2)
        now = time.time()
        if _last_ping is None:
            gone = now - _started > FIRST_PING_LIMIT
        else:
            gone = now - _last_ping > IDLE_LIMIT or (_bye_at and _bye_at > _last_ping and now - _bye_at > BYE_GRACE)
        if gone:
            srv.shutdown()
            return


# ---- helpers ------------------------------------------------------------------------------------

def rel(p: Path) -> str:
    return p.relative_to(BRAIN).as_posix()


def inside(rel_path: str, roots=None):
    """Resolve a brain-relative .md path; None if it leaves the brain (or the allowed roots)."""
    if not rel_path or not rel_path.endswith(".md") or "\0" in rel_path:
        return None
    p = (BRAIN / rel_path).resolve()
    try:
        r = p.relative_to(BRAIN.resolve())
    except ValueError:
        return None
    if roots and (len(r.parts) < 2 or r.parts[0] not in roots):
        return None
    return p


def open_path(target):
    target = str(target)
    if IS_WIN:
        os.startfile(target)  # noqa: S606 (Windows only)
    elif IS_MAC:
        subprocess.Popen(["open", target])
    else:
        subprocess.Popen(["xdg-open", target])


def overview():
    d = brain_view.collect()
    keep = ("id", "file", "title", "project", "cwd", "start", "end", "turns", "tickets", "outcome")
    d["sessions"] = [{k: s.get(k) for k in keep} for s in d["sessions"]]
    for p in d["projects"]:
        p.pop("cwds", None)
    d["office_root"] = ""
    cfg = TOOLS / "brain.config.json"
    if cfg.exists():
        try:
            d["office_root"] = json.loads(cfg.read_text(encoding="utf-8-sig")).get("office_root", "")
        except ValueError:
            pass
    return d


def search(q: str, notes_only: bool, limit_files=150):
    needle = q.lower().strip()
    if len(needle) < 2:
        return {"q": q, "files": [], "hits": 0}
    dirs = SEARCH_DIRS + ([] if notes_only else ["sessions"])
    found = []
    for d in dirs:
        base = BRAIN / d
        if not base.exists():
            continue
        for f in base.rglob("*.md"):
            try:
                text = f.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            low = text.lower()
            if needle not in low:
                continue
            lines = text.splitlines()
            hits = [(i + 1, l.strip()) for i, l in enumerate(lines) if needle in l.lower()]
            title = next((l.lstrip("# ").strip() for l in lines[:15] if l.startswith("# ")), f.stem)
            found.append({"file": rel(f), "title": title, "area": d, "count": len(hits),
                          "mtime": f.stat().st_mtime,
                          "lines": [{"n": n, "text": t[:220]} for n, t in hits[:4]]})
    found.sort(key=lambda r: (r["area"] == "sessions", -r["mtime"]))
    return {"q": q, "files": found[:limit_files], "hits": sum(r["count"] for r in found), "total_files": len(found)}


def save_note(text: str, project: str):
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    if project:
        safe = "".join(c for c in project if c.isalnum() or c in "-_. ").strip()
        if not safe:
            raise ValueError("bad project name")
        f = BRAIN / "projects" / f"{safe}.md"
        if not f.exists():
            tpl = BRAIN / "projects" / "_template.md"
            head = tpl.read_text(encoding="utf-8-sig").replace("<project folder name>", safe) if tpl.exists() \
                else f"# {safe}\n"
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(head, encoding="utf-8", newline="\n")
        with open(f, "a", encoding="utf-8", newline="\n") as fh:
            fh.write(f"\n- {stamp} (note): {text}\n")
    else:
        f = BRAIN / "inbox" / f"{datetime.now():%Y-%m}.md"
        f.parent.mkdir(parents=True, exist_ok=True)
        if not f.exists():
            f.write_text(f"# Inbox {datetime.now():%Y-%m}\n\nQuick captures. Ask Claude to sort them into "
                         "projects/, knowledge/ or decisions/.\n", encoding="utf-8", newline="\n")
        with open(f, "a", encoding="utf-8", newline="\n") as fh:
            fh.write(f"\n## {stamp} - note - from the {APP_NAME} app\n\n{text}\n")
    return rel(f)


def write_file(rel_path: str, text: str, create: bool):
    p = inside(rel_path, EDITABLE)
    if not p:
        raise ValueError("Only notes in profile/, projects/, knowledge/, decisions/, prompts/ and inbox/ can be edited.")
    if create and p.exists():
        raise ValueError(f"{rel_path} already exists.")
    if not create and not p.exists():
        raise ValueError(f"{rel_path} does not exist.")
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp-app")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(tmp, p)
    return rel(p)


def run_report(period: str, scope: str, repo: str):
    args = [sys.executable, str(TOOLS / "brain_report.py"), period or "week"]
    if scope in ("office", "personal"):
        args += ["--scope", scope]
    if repo:
        args += ["--repo", repo]
    kw = {"creationflags": 0x08000000} if IS_WIN else {}  # CREATE_NO_WINDOW
    r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
                       env=dict(os.environ, PYTHONIOENCODING="utf-8"), **kw)
    out = r.stdout
    saved = ""
    lines = out.rstrip().splitlines()
    if lines and lines[-1].startswith("Saved: "):
        saved = lines[-1][7:].strip()
        out = "\n".join(lines[:-1]).rstrip() + "\n"
    if r.returncode != 0:
        out += "\n" + r.stderr
    try:
        saved = rel(Path(saved)) if saved else ""
    except ValueError:
        pass
    return {"text": out, "saved": saved, "ok": r.returncode == 0}


def run_sync():
    kw = {"creationflags": 0x08000000} if IS_WIN else {}
    r = subprocess.run([sys.executable, str(TOOLS / "brain_save.py"), "backfill"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=600, **kw)
    tail = (r.stdout + r.stderr).strip().splitlines()[-6:]
    return {"ok": r.returncode == 0, "text": "\n".join(tail)}


def action(name: str, arg: str):
    if name == "open-folder":
        open_path(BRAIN)
    elif name == "open-file":
        p = inside(arg) or brain_server.safe_file(arg)
        if not p or not p.exists():
            raise ValueError("file not found")
        open_path(p)
    elif name == "reveal":
        p = inside(arg)
        if not p or not p.exists():
            raise ValueError("file not found")
        if IS_WIN:
            subprocess.Popen(["explorer", "/select,", str(p)])
        elif IS_MAC:
            subprocess.Popen(["open", "-R", str(p)])
        else:
            open_path(p.parent)
    elif name == "code":
        code = shutil.which("code") or shutil.which("code.cmd")
        if not code:
            raise ValueError("VS Code's `code` command was not found on PATH.")
        subprocess.Popen([code, str(BRAIN)] + ([str(inside(arg))] if arg and inside(arg) else []),
                         **({"creationflags": 0x08000000} if IS_WIN else {}))
    elif name == "sync":
        return run_sync()
    elif name == "dashboard":
        open_path(brain_view.build())
    else:
        raise ValueError(f"unknown action {name}")
    return {"ok": True}


# ---- HTTP ---------------------------------------------------------------------------------------

class Handler(BaseHTTPRequestHandler):
    server_version = "ClaudeBrainApp"

    def send(self, code, body, ctype="application/json; charset=utf-8"):
        if not isinstance(body, (bytes, str)):
            body = json.dumps(body, ensure_ascii=False)
        b = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(b)

    def host_ok(self):
        # Blocks DNS-rebinding: only our own loopback names may talk to this server.
        port = self.server.server_address[1]
        return self.headers.get("Host", "") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def do_GET(self):
        global _last_ping
        if not self.host_ok():
            return self.send(403, "forbidden", "text/plain")
        u = urlparse(self.path)
        q = parse_qs(u.query)
        g = lambda k, d="": q.get(k, [d])[0]  # noqa: E731
        try:
            if u.path in ("/", "/index.html"):
                html = (TOOLS / "app.html").read_text(encoding="utf-8").replace("__BRAIN_TOKEN__", TOKEN)
                self.send(200, html, "text/html; charset=utf-8")
            elif u.path == "/graph":
                self.send(200, (TOOLS / "graph.html").read_text(encoding="utf-8"), "text/html; charset=utf-8")
            elif u.path in ("/icon.svg", "/favicon.ico"):
                self.send(200, (TOOLS / "app-icon.svg").read_bytes(), "image/svg+xml")
            elif u.path == "/api/hello":
                self.send(200, {"app": APP_ID})
            elif u.path == "/api/graph":
                self.send(200, brain_server.build_graph())
            elif u.path == "/api/file":
                p = brain_server.safe_file(g("path"))
                if not p:
                    return self.send(404, "not found", "text/plain")
                text = p.read_text(encoding="utf-8", errors="replace")
                if "meta" in q:
                    r = rel(p)
                    return self.send(200, {"path": r, "text": text, "editable": inside(r, EDITABLE) is not None,
                                           "modified": datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M")})
                self.send(200, text, "text/plain; charset=utf-8")
            elif u.path == "/api/overview":
                self.send(200, overview())
            elif u.path == "/api/search":
                self.send(200, search(g("q"), g("notes") == "1"))
            else:
                self.send(404, "not found", "text/plain")
        except Exception as ex:  # noqa: BLE001
            self.send(500, {"error": str(ex)})

    def do_POST(self):
        global _last_ping, _bye_at
        if not self.host_ok():
            return self.send(403, "forbidden", "text/plain")
        u = urlparse(self.path)
        # sendBeacon cannot set headers, so "bye" carries the token in the URL; everything else in a header,
        # which a page from any other site cannot send here without a CORS preflight this server never allows.
        token = self.headers.get("X-Brain-Token") or parse_qs(u.query).get("t", [""])[0]
        if not secrets.compare_digest(token, TOKEN):
            return self.send(403, {"error": "bad token"})
        n = int(self.headers.get("Content-Length") or 0)
        if n > 5_000_000:
            return self.send(413, {"error": "too large"})
        raw = self.rfile.read(n) if n else b""
        try:
            body = json.loads(raw or b"{}") if u.path != "/api/bye" else {}
            if u.path == "/api/ping":
                _last_ping = time.time()
                self.send(200, {"ok": True})
            elif u.path == "/api/bye":
                _bye_at = time.time()
                self.send(200, {"ok": True})
            elif u.path == "/api/note":
                text = (body.get("text") or "").strip()
                if not text:
                    return self.send(400, {"error": "Nothing to save."})
                self.send(200, {"ok": True, "file": save_note(text, (body.get("project") or "").strip())})
            elif u.path == "/api/save":
                self.send(200, {"ok": True, "file": write_file(body.get("path", ""), body.get("text", ""),
                                                               bool(body.get("create")))})
            elif u.path == "/api/report":
                self.send(200, run_report(body.get("period", "week"), body.get("scope", "all"), body.get("repo", "")))
            elif u.path == "/api/action":
                self.send(200, action(body.get("name", ""), body.get("arg", "")))
            else:
                self.send(404, {"error": "not found"})
        except ValueError as ex:
            self.send(400, {"error": str(ex)})
        except Exception as ex:  # noqa: BLE001
            self.send(500, {"error": str(ex)})

    def log_message(self, *args):
        pass


# ---- the app window -----------------------------------------------------------------------------

def find_chromium():
    env = os.environ.get("BRAIN_APP_BROWSER")
    if env and (Path(env).exists() or shutil.which(env)):
        return shutil.which(env) or env
    if IS_WIN:
        roots = [os.environ.get(k) for k in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")]
        rels = [r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe",
                r"BraveSoftware\Brave-Browser\Application\brave.exe", r"Chromium\Application\chrome.exe"]
        cands = [Path(r) / x for x in rels for r in roots if r]
    elif IS_MAC:
        apps = [("Google Chrome", "Google Chrome"), ("Microsoft Edge", "Microsoft Edge"),
                ("Brave Browser", "Brave Browser"), ("Chromium", "Chromium"), ("Vivaldi", "Vivaldi")]
        cands = [Path(base) / f"{a}.app/Contents/MacOS/{b}" for a, b in apps
                 for base in ("/Applications", str(Path.home() / "Applications"))]
    else:
        names = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge",
                 "microsoft-edge-stable", "brave-browser", "vivaldi-stable"]
        cands = [Path(w) for w in (shutil.which(n) for n in names) if w]
    return next((str(c) for c in cands if c.exists()), None)


def profile_dir() -> Path:
    if IS_WIN:
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local")
    elif IS_MAC:
        base = Path.home() / "Library/Caches"
    else:
        base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    return base / "claude-brain-app"


def open_window(url: str, force_browser=False):
    exe = None if force_browser else find_chromium()
    if exe:
        args = [exe, f"--app={url}", f"--user-data-dir={profile_dir()}", "--window-size=1280,840",
                "--no-first-run", "--no-default-browser-check", "--disable-sync", "--disable-extensions",
                f"--class={APP_ID}"]
        kw = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        if IS_WIN:
            kw["creationflags"] = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        else:
            kw["start_new_session"] = True
        try:
            subprocess.Popen(args, **kw)
            return
        except OSError:
            pass
    webbrowser.open(url)


def running(port: int) -> bool:
    try:
        with urlopen(f"http://127.0.0.1:{port}/api/hello", timeout=1.5) as r:
            return json.loads(r.read()).get("app") == APP_ID
    except (URLError, OSError, ValueError):
        return False


# ---- shortcuts ----------------------------------------------------------------------------------

def gui_python() -> str:
    exe = Path(sys.executable)
    if IS_WIN:
        w = exe.with_name("pythonw.exe")
        return str(w if w.exists() else exe)
    return str(exe)


def shortcut_paths(home=None):
    """Where the launcher goes: Start menu (+ Desktop) / ~/Applications / the app menu."""
    real = home is None or Path(home).resolve() == Path.home().resolve()
    home = Path(home) if home else Path.home()
    env = (lambda k: os.environ.get(k)) if real else (lambda k: None)  # a test home ignores the real env
    if IS_WIN:
        start = Path(env("APPDATA") or home / "AppData/Roaming") / "Microsoft/Windows/Start Menu/Programs"
        return [start / f"{APP_NAME}.lnk", home / "Desktop" / f"{APP_NAME}.lnk"]
    if IS_MAC:
        return [home / "Applications" / f"{APP_NAME}.app"]
    data = Path(env("XDG_DATA_HOME") or home / ".local/share")
    return [data / "applications" / f"{APP_ID}.desktop"]


def install_shortcut(home=None):
    me = str(Path(__file__).resolve())
    paths = shortcut_paths(home)
    target = paths[0]
    target.parent.mkdir(parents=True, exist_ok=True)
    if IS_WIN:
        ico = TOOLS / "app-icon.ico"
        ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:LNK);$s.TargetPath=$env:PYW;"
              "$s.Arguments='\"'+$env:APP+'\"';$s.WorkingDirectory=$env:DIR;$s.Description='Claude Brain';"
              + ("$s.IconLocation=$env:ICO;" if ico.exists() else "") + "$s.Save()")
        env = dict(os.environ, LNK=str(target), PYW=gui_python(), APP=me, DIR=str(BRAIN), ICO=str(ico))
        subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], env=env, check=True)
        desk = paths[1]
        if desk.parent.exists():
            shutil.copy2(target, desk)
            print(f"  created  {desk}")
    elif IS_MAC:
        macos = target / "Contents" / "MacOS"
        macos.mkdir(parents=True, exist_ok=True)
        (target / "Contents" / "Info.plist").write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>{APP_NAME}</string>
<key>CFBundleDisplayName</key><string>{APP_NAME}</string>
<key>CFBundleIdentifier</key><string>local.claude-brain.app</string>
<key>CFBundleVersion</key><string>1.0</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleExecutable</key><string>run</string>
<key>LSUIElement</key><true/>
</dict></plist>
""", encoding="utf-8")
        run = macos / "run"
        run.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{me}" "$@"\n', encoding="utf-8", newline="\n")
        run.chmod(0o755)
    else:
        target.write_text(f"""[Desktop Entry]
Type=Application
Name={APP_NAME}
Comment=Your AI work memory
Exec="{sys.executable}" "{me}"
Icon={TOOLS / 'app-icon.svg'}
Terminal=false
Categories=Utility;Development;
StartupWMClass={APP_ID}
""", encoding="utf-8", newline="\n")
        target.chmod(0o755)
    print(f"  created  {target}")


def remove_shortcut(home=None):
    for t in shortcut_paths(home):
        if t.is_dir():
            shutil.rmtree(t)
        elif t.exists():
            t.unlink()
        else:
            continue
        print(f"  removed  {t}")


# ---- main ---------------------------------------------------------------------------------------

def main(argv):
    if "-h" in argv or "--help" in argv:
        print(__doc__)
        return 0
    if "--install-shortcut" in argv:
        install_shortcut()
        return 0
    if "--remove-shortcut" in argv:
        remove_shortcut()
        return 0
    port = DEFAULT_PORT
    if "--port" in argv:
        port = int(argv[argv.index("--port") + 1])
    force_browser = "--browser" in argv
    url = f"http://127.0.0.1:{port}/"

    if running(port):  # one app at a time: just show another window
        open_window(url, force_browser)
        return 0
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    except OSError:
        print(f"Port {port} is in use by another program. Try: brain app --port 4446", file=sys.stderr)
        return 1
    srv.daemon_threads = True
    threading.Thread(target=reaper, args=(srv,), daemon=True).start()
    print(f"{APP_NAME} running at {url} (local only). Close the app window to stop.", flush=True)
    if "--no-window" not in argv:
        open_window(url, force_browser)
    try:
        srv.serve_forever(poll_interval=1)
    except KeyboardInterrupt:
        pass
    srv.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
