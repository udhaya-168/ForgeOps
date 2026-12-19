#!/usr/bin/env python3
"""Minimal webhook receiver for Alertmanager notifications.

Appends one line per alert to /sink/notifications.log so the routing can be
verified end to end without an external notification service.
"""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

LOG_PATH = "/sink/notifications.log"


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length)
        try:
            payload = json.loads(body or b"{}")
            status = payload.get("status", "?")
            with open(LOG_PATH, "a", encoding="utf-8") as log:
                for alert in payload.get("alerts", []):
                    labels = alert.get("labels", {})
                    annotations = alert.get("annotations", {})
                    log.write(
                        f"{status:8} {labels.get('alertname', '?'):24} "
                        f"severity={labels.get('severity', '?'):8} "
                        f"target={labels.get('instance', '-'):40} "
                        f"{annotations.get('summary', '')}\n"
                    )
        except Exception as exc:  # never fail the webhook
            with open(LOG_PATH, "a", encoding="utf-8") as log:
                log.write(f"ERROR parsing payload: {exc}\n")
        self.send_response(200)
        self.end_headers()

    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"alert sink OK\n")

    def log_message(self, *args):  # keep container logs quiet
        pass


if __name__ == "__main__":
    HTTPServer(("127.0.0.1", 9095), Handler).serve_forever()
