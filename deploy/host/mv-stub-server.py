#!/usr/bin/env python3
"""A few-MB stand-in for the front or the backend, for the serial rehearsal only."""
import json, os, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
port = int(sys.argv[1]); bid = sys.argv[2]; burl = sys.argv[3] if len(sys.argv) > 3 else ""
class H(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        b = body.encode()
        self.send_response(code); self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        p = self.path.split("?")[0]
        if p == "/healthz":
            self._send(200, json.dumps({"status": "ok", "buildId": bid, "release": bid}))
        elif p == "/api/health":
            self._send(200, json.dumps({"status": "ok", "service": "manavivaha-api", "buildId": bid}))
        elif p.startswith("/castes/") or p == "/matches" or p == "/":
            self._send(200, "<html><body>stub " + bid + "</body></html>", "text/html")
        else:
            self._send(404, "{}")
    def log_message(self, *a): pass
HTTPServer(("127.0.0.1", port), H).serve_forever()
