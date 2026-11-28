#!/usr/bin/env python3
"""BetterSISSearch static server with anonymous visit counting.

Public files are listed in PUBLIC; everything else in this directory
(scrape scripts, data parts, logs, the salt) returns 404.

Counting is first-party and stores no personal data:
  visitor key = sha256(day | salt | ip | user-agent)[:10]
The salt is random once, per day it is mixed with the date, so a key is
only meaningful for the day it was written and cannot be linked across
days. IP and user-agent are never written to disk.
"""
import argparse
import hashlib
import os
import secrets
import sys
import threading
import time
from datetime import date
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.join(ROOT, "logs")
HITS = os.path.join(LOG_DIR, "hits.tsv")
SALT = os.path.join(LOG_DIR, ".salt")

PAGES = {"/", "/index.html", "/tutorial.html"}
BOOT = {"/data/courses.json"}   # only fetched when the app's JS actually runs
FILES = {
    "/data/courses.json",
    "/assets/fig-find.png",
    "/assets/fig-find-dark.png",
    "/assets/fig-sections.png",
    "/assets/fig-sections-dark.png",
    "/assets/fig-confirm.png",
    "/assets/fig-confirm-dark.png",
    "/assets/sis-cart.png",
}
PUBLIC = PAGES | FILES

_lock = threading.Lock()
_master = None


def master_salt():
    global _master
    if _master:
        return _master
    os.makedirs(LOG_DIR, exist_ok=True)
    if not os.path.exists(SALT):
        fd = os.open(SALT, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(secrets.token_hex(32))
    with open(SALT) as f:
        _master = f.read().strip()
    return _master


def visitor_key(ip, ua, day):
    raw = f"{day}|{master_salt()}|{ip}|{ua}".encode()
    return hashlib.sha256(raw).hexdigest()[:10]


def record(path, ip, ua):
    day = date.today().isoformat()
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')}\t{day}\t{visitor_key(ip, ua, day)}\t{path}\n"
    with _lock:
        with open(HITS, "a", encoding="utf-8") as f:
            f.write(line)


def is_prefetch(headers):
    """Browsers and chat apps fetch links speculatively; those are not visits."""
    for name in ("Sec-Purpose", "Purpose", "X-Purpose", "X-Moz"):
        value = (headers.get(name) or "").lower()
        if "prefetch" in value or "prerender" in value or "preview" in value:
            return True
    return False


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        exc = sys.exc_info()[1]
        if isinstance(exc, (ConnectionResetError, BrokenPipeError)):
            return
        super().handle_error(request, client_address)


class Handler(SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 30  # idle keep-alive connections must not pin a thread forever

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    def send_head(self):
        path = self.path.split("?", 1)[0].split("#", 1)[0] or "/"
        if path not in PUBLIC:
            self.send_error(404, "Not Found")
            return None
        if path in (PAGES | BOOT) and self.command == "GET" and not is_prefetch(self.headers):
            try:
                record(path, self.client_address[0], self.headers.get("User-Agent", ""))
            except Exception:
                pass
        return super().send_head()

    def log_message(self, fmt, *args):
        if os.environ.get("BSS_LOG"):
            super().log_message(fmt, *args)


def main():
    ap = argparse.ArgumentParser(description="BetterSISSearch server")
    ap.add_argument("--port", type=int, default=8088)
    ap.add_argument("--bind", default="0.0.0.0")
    args = ap.parse_args()

    master_salt()
    srv = Server((args.bind, args.port), Handler)
    print(f"serving {ROOT} on http://{args.bind}:{args.port}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
