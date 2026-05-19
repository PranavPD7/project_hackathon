"""
Tiny HTTP server on port 5173 that catches the Microsoft OAuth callback
and forwards the auth code to the FastAPI backend on port 8000.
Run this before starting the Teams OAuth flow:
    python oauth_bridge.py
"""
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import requests, sys

BACKEND = "http://localhost:8000"

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/auth/callback":
            qs = parse_qs(parsed.query)
            code = qs.get("code", [None])[0]
            if code:
                try:
                    r = requests.get(f"{BACKEND}/teams/callback", params={"code": code}, timeout=30)
                    r.raise_for_status()
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html")
                    self.end_headers()
                    self.wfile.write(b"<h2>Teams connected! You can close this tab and go back to Streamlit.</h2>")
                    print(f"\n[OK] Token exchanged successfully. You can stop this server (Ctrl+C).")
                except Exception as e:
                    self.send_response(500)
                    self.send_header("Content-Type", "text/html")
                    self.end_headers()
                    self.wfile.write(f"<h2>Error: {e}</h2>".encode())
                    print(f"\n[ERROR] {e}")
            else:
                error = qs.get("error_description", qs.get("error", ["unknown"]))[0]
                self.send_response(400)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(f"<h2>OAuth error: {error}</h2>".encode())
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, fmt, *args):
        pass  # suppress noisy logs

if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1", 5173), Handler)
    print("OAuth bridge listening on http://localhost:5173 ...")
    print("Now go to Teams Calendar page in Streamlit and click 'Connect Microsoft Teams'.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
        sys.exit(0)
