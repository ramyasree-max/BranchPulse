"""Serve the BranchPulse dashboard and its read-only analytics API."""
import csv
import json
import os
import sqlite3
from contextlib import closing
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent

QUERIES = {
    "branches": """
        SELECT b.name, COUNT(t.transaction_id)
        FROM branch b LEFT JOIN bank_transaction t ON b.branch_id = t.branch_id
        GROUP BY b.branch_id, b.name ORDER BY 2 DESC, 1
    """,
    "months": """
        SELECT SUBSTR(CAST(day AS TEXT), 1, 7), COUNT(*)
        FROM bank_transaction GROUP BY 1 ORDER BY 1
    """,
    "shares": """
        WITH branch_totals AS (
            SELECT b.name, COUNT(t.transaction_id) AS total
            FROM branch b LEFT JOIN bank_transaction t ON b.branch_id = t.branch_id
            GROUP BY b.branch_id, b.name
        )
        SELECT name, COALESCE(100.0 * total / NULLIF(SUM(total) OVER (), 0), 0)
        FROM branch_totals ORDER BY 2 DESC, 1
    """,
    "statuses": "SELECT status, COUNT(*) FROM bank_transaction GROUP BY status",
}

def open_snapshot():
    connection = sqlite3.connect(":memory:")
    connection.executescript("""
        CREATE TABLE branch (branch_id TEXT PRIMARY KEY, name TEXT);
        CREATE TABLE bank_transaction (
            transaction_id TEXT PRIMARY KEY, branch_id TEXT, day TEXT, status TEXT
        );
    """)
    columns_by_table = {
        "branch": ("branch_id", "name"),
        "bank_transaction": ("transaction_id", "branch_id", "day", "status"),
    }
    for table, columns in columns_by_table.items():
        with (ROOT / "evidence" / f"{table}.csv").open(newline="", encoding="utf-8") as file:
            placeholders = ", ".join("?" for _ in columns)
            connection.executemany(
                f"INSERT INTO {table} VALUES ({placeholders})",
                (tuple(row[column] for column in columns) for row in csv.DictReader(file)),
            )
    return connection

def analytics():
    database_url = os.environ.get("DATABASE_URL")
    if database_url:
        import psycopg2
        connection = psycopg2.connect(database_url, connect_timeout=8)
        connection.set_session(readonly=True, isolation_level="REPEATABLE READ")
    else:
        connection = open_snapshot()

    result = {"source": "postgresql" if database_url else "snapshot"}
    with closing(connection), closing(connection.cursor()) as cursor:
        for key, query in QUERIES.items():
            cursor.execute(query)
            result[key] = [[name, float(value) if key == "shares" else value]
                           for name, value in cursor.fetchall()]
    return result

class DashboardHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/api/health":
            self.send_json({"status": "ok"})
        elif path == "/api/analytics":
            try:
                result = analytics()
            except Exception as exc:
                self.log_error("Analytics failed (%s)", type(exc).__name__)
                self.send_json({"error": "Analytics data is temporarily unavailable."}, 503)
                return
            self.send_json(result)
        else:
            super().do_GET()

    def send_json(self, payload, status=200):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

if __name__ == "__main__":
    handler = partial(DashboardHandler, directory=str(ROOT / "dashboard"))
    port = int(os.environ.get("PORT", "8080"))
    ThreadingHTTPServer(("0.0.0.0", port), handler).serve_forever()
