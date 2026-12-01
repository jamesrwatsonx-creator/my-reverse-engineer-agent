"""Owned, ephemeral service-request form; no external traffic or storage."""
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs


class Handler(BaseHTTPRequestHandler):
    def page(self, message, status=200):
        body = ('<!doctype html><html lang="en"><title>Service request</title>'
                '<h1>Submit a service request</h1><form method="post" action="/">'
                '<label for="issue">Issue</label><input id="issue" name="issue" required>'
                '<button type="submit">Submit request</button></form>'
                f'<p role="status">{escape(message)}</p></html>').encode()
        self.send_response(status)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.page('No request submitted')

    def do_POST(self):
        data = self.rfile.read(int(self.headers['Content-Length'])).decode()
        issue = parse_qs(data).get('issue', [''])[0].strip()
        if not issue:
            self.page('Issue is required', 400)
        else:
            self.page('Request submitted: ' + issue)

    def log_message(self, *args):
        pass


def server():
    return ThreadingHTTPServer(('127.0.0.1', 0), Handler)
