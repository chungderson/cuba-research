#!/usr/bin/env python3
"""Cuba developments tracker: static page, event store and a news wire feed.

Stdlib only. Run: python3 server.py --host 100.107.5.27 --port 8741
"""
import argparse, json, re, threading, time, urllib.parse, urllib.request, uuid
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

import odds

ROOT = Path(__file__).resolve().parent
SEED = ROOT / "data" / "events.json"      # curated, sourced entries
ADDED = ROOT / "data" / "added.json"      # entries added from the page
LOCK = threading.Lock()
WIRE_TTL = 600
WIRE_QUERIES = ["Cuba United States", "Cuba Rubio", "Havana Guantanamo", "Cuba sanctions"]
_wire = {"t": 0, "items": []}

URL_RE = re.compile(r"^https?://[^\s]+$")
POST_RE = re.compile(r"^https?://(www\.)?(x|twitter)\.com/[A-Za-z0-9_]+/status/\d+")


def load(p):
    try:
        return json.loads(p.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def fetch_wire():
    if time.time() - _wire["t"] < WIRE_TTL and _wire["items"]:
        return _wire["items"]
    seen, items = set(), []
    for q in WIRE_QUERIES:
        url = ("https://news.google.com/rss/search?q=" + urllib.parse.quote(q + " when:7d")
               + "&hl=en-US&gl=US&ceid=US:en")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (tracker)"})
            root = ET.fromstring(urllib.request.urlopen(req, timeout=15).read())
        except Exception:
            continue
        for it in root.iter("item"):
            title = (it.findtext("title") or "").strip()
            src = it.find("source")
            name = src.text.strip() if src is not None and src.text else ""
            if name and title.endswith(" - " + name):
                title = title[: -len(name) - 3]
            key = title.lower()[:80]
            if key in seen:
                continue
            seen.add(key)
            try:
                ts = parsedate_to_datetime(it.findtext("pubDate")).timestamp()
            except Exception:
                ts = 0
            items.append({"title": title, "source": name, "url": it.findtext("link"), "ts": ts})
    items.sort(key=lambda x: -x["ts"])
    if items:
        _wire.update(t=time.time(), items=items[:80])
    return _wire["items"]


class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(ROOT / "static"), **k)

    def log_message(self, *a):
        pass

    def send_json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/api/events"):
            seed = [dict(e, origin="curated") for e in load(SEED)]
            added = [dict(e, origin="added") for e in load(ADDED)]
            ev = sorted(seed + added, key=lambda e: e.get("date", ""), reverse=True)
            return self.send_json(ev)
        if self.path.startswith("/api/wire"):
            return self.send_json({"fetched": _wire["t"], "items": fetch_wire()})
        if self.path.startswith("/api/odds"):
            return self.send_json(odds.api())
        return super().do_GET()

    def do_POST(self):
        if self.path == "/api/events":
            try:
                d = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0))
                e = {
                    "id": "u-" + uuid.uuid4().hex[:8],
                    "date": str(d["date"])[:10],
                    "title": str(d["title"]).strip()[:200],
                    "summary": str(d.get("summary", "")).strip()[:1500],
                    "category": str(d.get("category", "other"))[:30],
                    "status": "unreviewed",
                    "sources": [{"name": re.sub(r"^www\.", "", urllib.parse.urlparse(u).netloc), "url": u}
                                for u in d.get("sources", []) if URL_RE.match(u)][:6],
                    "posts": [u for u in d.get("posts", []) if POST_RE.match(u)][:6],
                    "added_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                }
                if not re.match(r"^\d{4}-\d{2}-\d{2}$", e["date"]) or not e["title"]:
                    raise ValueError("date and title are required")
            except Exception as ex:
                return self.send_json({"error": str(ex)}, 400)
            with LOCK:
                rows = load(ADDED)
                rows.append(e)
                ADDED.write_text(json.dumps(rows, indent=1))
            return self.send_json(e, 201)
        if self.path.startswith("/api/delete/"):
            eid = self.path.rsplit("/", 1)[-1]
            with LOCK:
                rows = load(ADDED)
                ADDED.write_text(json.dumps([r for r in rows if r["id"] != eid], indent=1))
            return self.send_json({"ok": True})
        self.send_json({"error": "not found"}, 404)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8741)
    a = ap.parse_args()
    ThreadingHTTPServer((a.host, a.port), H).serve_forever()
