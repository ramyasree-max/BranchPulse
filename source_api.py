"""Optional backend-only paginated API to demonstrate HTTP extraction."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

DATA = Path(__file__).resolve().parent / 'data' / 'transactions.json'

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        if url.path != '/source/transactions':
            self.send_error(404, 'Not found')
            return
        try:
            offset = int(parse_qs(url.query).get('offset', ['0'])[0])
            if offset < 0:
                raise ValueError()
        except ValueError:
            self.send_error(400, 'offset must be a nonnegative integer')
            return
        rows = json.loads(DATA.read_text(encoding='utf-8'))
        payload = json.dumps({'total': len(rows), 'items': rows[offset:offset + 250]}).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

if __name__ == '__main__':
    print('Backend-only API: http://127.0.0.1:8000/source/transactions?offset=0')
    ThreadingHTTPServer(('127.0.0.1', 8000), Handler).serve_forever()
