"""Serve the desktop demo on a private loopback port."""
import argparse
import json
import webbrowser
from contextlib import ExitStack, closing
from tempfile import TemporaryDirectory
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import URLError

from evaluate import extract
from ledger import connect, submit
from policy import AUTO_LIMIT

ROOT = Path(__file__).resolve().parent
DB = ROOT / "desk.sqlite3"


class DeskSite(BaseHTTPRequestHandler):
    def reply(self, status, value, html=False):
        body = value if html else json.dumps(value).encode()
        self.send_response(status)
        self.send_header("Content-Type", ("text/html" if html else "application/json") + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            return self.reply(200, (ROOT / "website.html").read_bytes(), True)
        if self.path != "/state":
            return self.reply(404, {"error": "Page unavailable"})
        with closing(connect(DB)) as db, db:
            db.execute("BEGIN")
            orders = [dict(r) for r in db.execute("SELECT * FROM orders ORDER BY id")]
            recent = [dict(r) for r in db.execute("SELECT * FROM decisions ORDER BY rowid DESC LIMIT 12")]
        self.reply(200, {"orders": orders, "recent": recent, "limit": AUTO_LIMIT})

    def do_POST(self):
        origin = f"http://127.0.0.1:{self.server.server_port}"
        if self.headers.get("Origin") != origin or self.headers.get_content_type() != "application/json":
            return self.reply(403, {"error": "Open the page using the local launcher."})
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 32000:
                raise ValueError("Request is empty or too long.")
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError("Expected a request object.")
            if self.path == "/extract":
                message = data.get("message")
                if not isinstance(message, str) or not message.strip():
                    raise ValueError("Enter a customer message first.")
                try:
                    amount = extract("llama3.2:3b", message)
                except (URLError, TimeoutError, ValueError, KeyError, TypeError):
                    return self.reply(503, {"error": "Llama is unavailable. Open Ollama and retry, or enter an amount manually."})
                return self.reply(200, {"amount": amount})
            if self.path == "/submit":
                with closing(connect(DB)) as db:
                    outcome, reason, replay = submit(db, data.get("ticket"), data.get("order"), data.get("amount"))
                return self.reply(200, {"outcome": outcome, "reason": reason, "replay": replay})
            self.reply(404, {"error": "Unknown action"})
        except ValueError as error:
            self.reply(400, {"error": str(error)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fresh", action="store_true", help="Start a temporary demo with zero refunds")
    args = parser.parse_args()
    with ExitStack() as stack:
        if args.fresh:
            DB = Path(stack.enter_context(TemporaryDirectory())) / "demo.sqlite3"
        server = stack.enter_context(ThreadingHTTPServer(("127.0.0.1", 0), DeskSite))
        address = f"http://127.0.0.1:{server.server_port}"
        print(f"Refund Desk is open at {address}. Keep this window open while using the site.", flush=True)
        webbrowser.open(address)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
