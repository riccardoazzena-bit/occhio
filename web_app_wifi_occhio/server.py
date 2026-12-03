#!/usr/bin/env python3
"""Server HTTP per OCCHIO - Rete (versione elaborata).

Endpoints:
  GET  /           -> index.html
  GET  /api/status -> JSON ricco: dispositivi, conteggi, subnet, uptime, timestamp
  GET  /api/devices -> JSON lista dispositivi
  GET  /api/ping   -> health check JSON {ok, ts}
  POST /api/scan   -> avvia scansione ARP in background
  GET  /styles.css, /app.js -> asset statici

Eseguire: python3 server.py  (poi http://localhost:8002)
"""

import http.server
import json
import os
import threading
import time
from http.server import ThreadingHTTPServer

from scanner import scan_network

PORT = int(os.environ.get("PORT", "8002"))
START_TS = time.time()
ROOT = os.path.dirname(os.path.abspath(__file__))
SCAN_INTERVAL = 30

devices = []
last_scan = {}
scanning = False
scan_lock = threading.Lock()
run_lock = threading.Lock()


def do_scan():
    global devices, last_scan, scanning
    if not run_lock.acquire(blocking=False):
        return False
    with scan_lock:
        scanning = True
    try:
        res = scan_network()
        with scan_lock:
            devices = res.get("devices", [])
            last_scan = res
    except Exception as exc:  # noqa: BLE001
        print("Scan error:", exc)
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
        if self.path == "/":
            self._send_file("index.html", "text/html")
        elif self.path == "/api/status":
            with scan_lock:
                uptime = int(time.time() - START_TS)
                payload = {
                    "devices": devices.copy(),
                    "count": len(devices),
                    "unknown": last_scan.get("unknown", 0),
                    "subnet": last_scan.get("subnet"),
                    "server_ip": last_scan.get("server_ip"),
                    "mask": last_scan.get("mask"),
                    "scan_ts": last_scan.get("scan_ts"),
                    "error": last_scan.get("error"),
                    "scanning": scanning,
                    "uptime": uptime,
                    "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
                }
            self._send_json(payload)
        elif self.path == "/api/devices":
            with scan_lock:
                payload = devices.copy()
            self._send_json(payload)
        elif self.path == "/api/ping":
            self._send_json({"ok": True, "ts": time.strftime("%Y-%m-%d %H:%M:%S")})
        elif self.path == "/styles.css":
            self._send_file("styles.css", "text/css")
        elif self.path == "/app.js":
            self._send_file("app.js", "application/javascript")
        elif self.path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path == "/api/scan":
            started = not run_lock.locked()
            if started:
                threading.Thread(target=do_scan, daemon=True).start()
            self._send_json({"status": "scanning" if started else "already_scanning", "ts": time.strftime("%Y-%m-%d %H:%M:%S")})
        else:
            self.send_error(404)

    def _send_json(self, obj):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, filename, ctype):
        path = os.path.join(ROOT, filename)
        try:
            with open(path, "rb") as f:
                data = f.read()
        except FileNotFoundError:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format, *args):  # noqa: A002
        return


if __name__ == "__main__":
    threading.Thread(target=auto_scan_loop, daemon=True).start()
    with ReusableThreadingHTTPServer(("", PORT), Handler) as httpd:
        print(f"OCCHIO - Rete in ascolto su http://localhost:{PORT}")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nChiusura.")
