#!/usr/bin/env python3
"""Server HTTP per l'installazione artistica EROSIONE // OCCHIO.

Espone l'interfaccia WebGL della scultura e le API di rilevamento presenze Wi-Fi (ARP).
Avvio: python3 server.py  (http://localhost:8005)
"""

import http.server
import json
import os
import threading
import time
from http.server import ThreadingHTTPServer

from scanner import scan_network

PORT = int(os.environ.get("PORT", "8005"))
START_TS = time.time()
ROOT = os.path.dirname(os.path.abspath(__file__))
SCAN_INTERVAL = int(os.environ.get("SCAN_INTERVAL", "12"))

STATIC_TYPES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "application/javascript; charset=utf-8"),
    "/sculptures.js": ("sculptures.js", "application/javascript; charset=utf-8"),
    "/shatter.js": ("shatter.js", "application/javascript; charset=utf-8"),
    "/audio.js": ("audio.js", "application/javascript; charset=utf-8"),
    "/vendor/three.min.js": ("vendor/three.min.js", "application/javascript; charset=utf-8"),
    "/scultura_occhio.stl": ("modello_3d/scultura_occhio_web.stl", "application/octet-stream"),
    "/ratto_di_proserpina.stl": ("modello_3d/ratto_di_proserpina.stl", "application/octet-stream"),
}

devices = []
last_scan = {}
scan_id = 0
scanning = False
scan_lock = threading.Lock()
run_lock = threading.Lock()


def do_scan():
    global devices, last_scan, scanning, scan_id
    if not run_lock.acquire(blocking=False):
        return False
    with scan_lock:
        scanning = True
    try:
        res = scan_network()
        with scan_lock:
            devices = res.get("devices", [])
            last_scan = res
            scan_id += 1
    except Exception as exc:  # noqa: BLE001
        print("Errore scansione:", exc)
    finally:
        with scan_lock:
            scanning = False
        run_lock.release()
    return True


def auto_scan_loop():
    while True:
        do_scan()
        time.sleep(SCAN_INTERVAL)


class ReusableThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in STATIC_TYPES:
            rel_path, ctype = STATIC_TYPES[path]
            self._send_file(rel_path, ctype)
        elif path == "/api/status":
            with scan_lock:
                payload = {
                    "devices": devices.copy(),
                    "count": len(devices),
                    "unknown": last_scan.get("unknown", 0),
                    "new_macs": last_scan.get("new_macs", []),
                    "new_count": last_scan.get("new_count", 0),
                    "departed_count": last_scan.get("departed_count", 0),
                    "scan_id": scan_id,
                    "subnet": last_scan.get("subnet"),
                    "server_ip": last_scan.get("server_ip"),
                    "scan_ts": last_scan.get("scan_ts"),
                    "error": last_scan.get("error"),
                    "scanning": scanning,
                    "uptime": int(time.time() - START_TS),
                    "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
                }
            self._send_json(payload)
        elif path == "/api/ping":
            self._send_json({"ok": True, "scan_id": scan_id, "ts": time.strftime("%Y-%m-%d %H:%M:%S")})
        elif path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
        else:
            self.send_error(404)

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        if path == "/api/scan":
            started = not run_lock.locked()
            if started:
                threading.Thread(target=do_scan, daemon=True).start()
            self._send_json({
                "status": "scanning" if started else "already_scanning",
                "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
            })
        else:
            self.send_error(404)

    def _send_json(self, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, rel_path, ctype):
        full_path = os.path.join(ROOT, rel_path)
        try:
            with open(full_path, "rb") as f:
                data = f.read()
        except FileNotFoundError:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format, *args):  # noqa: A002
        return


if __name__ == "__main__":
    threading.Thread(target=auto_scan_loop, daemon=True).start()
    with ReusableThreadingHTTPServer(("", PORT), Handler) as httpd:
        print(f"EROSIONE // OCCHIO attivo su http://localhost:{PORT}")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nChiusura.")
