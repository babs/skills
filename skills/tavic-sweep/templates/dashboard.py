#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["openpyxl>=3.1"]
# ///
"""Read-only live dashboard for a TAVIC sweep. Run: uv run ./dashboard.py"""

import html
import json
import os
import sqlite3
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import sweep_db

# Set SWEEP_DASH_HOST to your container bridge IP if proxying from a containerized Traefik/Caddy;
# never bind 0.0.0.0 without TLS and access control.
ADDRESS = (
    os.environ.get("SWEEP_DASH_HOST", "127.0.0.1"),
    int(os.environ.get("SWEEP_DASH_PORT", "8770")),
)
ALLOWED_HOSTS = {
    "localhost",
    "127.0.0.1",
    "::1",
    "host.docker.internal",
    ADDRESS[0].lower(),
    *(h.strip().lower() for h in os.environ.get("SWEEP_DASH_ALLOWED_HOSTS", "").split(",") if h.strip()),
}
PAGE = Path(__file__).with_name("dashboard.html")
XLSX_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def rows(con: sqlite3.Connection, sql: str) -> list[dict[str, Any]]:
    return [dict(r) for r in con.execute(sql)]


def host_allowed(header: str | None) -> bool:
    if not header:
        return True
    parsed = urlsplit(f"//{header.strip()}")
    return (parsed.hostname or "").lower() in ALLOWED_HOSTS


def state() -> dict[str, Any]:
    con = sweep_db.connect(readonly=True)
    try:
        run_rows = rows(con, "SELECT * FROM runs")
        if not run_rows:
            raise LookupError("sweep not initialised")
        return {
            "run": run_rows[0],
            "tiers": rows(
                con,
                "SELECT tier, count(*) total, sum(status='done') done, "
                "sum(status IN ('assigned','in_progress')) in_review, sum(lines) lines, "
                "sum(CASE WHEN status='done' THEN lines ELSE 0 END) lines_done "
                "FROM files GROUP BY tier",
            ),
            "active": rows(
                con,
                "SELECT batch, min(tier) tier, count(*) total, sum(status='done') done, "
                "sum(status IN ('assigned','in_progress')) in_review, max(model_used) model_used, "
                "min(started_at) started_at, "
                "max(CASE WHEN status='in_progress' THEN path END) path FROM files GROUP BY batch "
                "HAVING in_review > 0 ORDER BY min(seq)",
            ),
            "counts": rows(con, "SELECT severity, verification, count(*) n FROM findings GROUP BY 1, 2"),
            "events": rows(con, "SELECT * FROM events ORDER BY id DESC LIMIT 200"),
            "backlog": sweep_db.backlog(con),
            "findings_rev": con.execute(
                "SELECT count(*) || ':' || coalesce(max(updated_at),'') || ':' || "
                "coalesce((SELECT max(id) FROM events),0) FROM findings"
            ).fetchone()[0],
        }
    finally:
        con.close()


def table(sql: str) -> list[dict[str, Any]]:
    con = sweep_db.connect(readonly=True)
    try:
        return rows(con, sql)
    finally:
        con.close()


class Handler(BaseHTTPRequestHandler):
    def send(self, status: int, ctype: str, body: bytes, **headers: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
            "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'",
        )
        for k, v in headers.items():
            self.send_header(k.replace("_", "-"), v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_GET(self) -> None:
        if not host_allowed(self.headers.get("Host")):
            self.send(403, "application/json", b'{"error":"disallowed host"}')
            return
        path = urlsplit(self.path).path
        try:
            if path == "/healthz":
                self.send(200, "application/json", b'{"status":"ok"}')
            elif path == "/":
                body = PAGE.read_text(encoding="utf-8").replace(
                    "{{PROJECT_NAME}}", html.escape(sweep_db.PROJECT_NAME)
                )
                self.send(200, "text/html; charset=utf-8", body.encode("utf-8"))
            elif path == "/export.xlsx":
                self.send(
                    200,
                    XLSX_TYPE,
                    sweep_db.build_xlsx(),
                    Content_Disposition='attachment; filename="sweep-report.xlsx"',
                )
            elif path in ("/api/state", "/api/files", "/api/findings"):
                data: Any = {
                    "/api/state": state,
                    "/api/files": lambda: table("SELECT * FROM files ORDER BY seq"),
                    "/api/findings": lambda: table("SELECT * FROM findings ORDER BY id"),
                }[path]()
                self.send(200, "application/json", json.dumps(data).encode())
            else:
                self.send(404, "application/json", b'{"error":"not found"}')
        except (sqlite3.Error, LookupError) as exc:
            self.log_error("%s", exc)
            self.send(503, "application/json", b'{"error":"database unavailable"}')

    do_HEAD = do_GET

    def log_message(self, format: str, *args: Any) -> None:
        if format != '"%s" %s %s' or str(args[1])[0] in "45":
            print(json.dumps({"event": "http", "detail": format % args}), file=sys.stdout, flush=True)


if __name__ == "__main__":
    server = ThreadingHTTPServer(ADDRESS, Handler)
    print(json.dumps({"event": "startup", "address": list(server.server_address)}), flush=True)
    server.serve_forever()
