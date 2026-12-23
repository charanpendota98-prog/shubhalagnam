#!/usr/bin/env python3
"""A stub HTTP server for test_health_probe.sh. Answers every GET with either JSON or HTML.

  test_health_probe_stub.py <port> json|html
"""
import http.server
import socketserver
import sys

port = int(sys.argv[1])
mode = sys.argv[2] if len(sys.argv) > 2 else "json"


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if mode == "html":
            body = b"<html><body>ok</body></html>"
            ctype = "text/html"
        else:
            body = b'{"total":0,"count":0,"results":[],"teaser":true}'
            ctype = "application/json"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


socketserver.TCPServer.allow_reuse_address = True
with socketserver.TCPServer(("127.0.0.1", port), Handler) as srv:
    srv.serve_forever()
