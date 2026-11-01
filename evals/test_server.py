"""
test_server.py — Lightweight local HTTP server for offline evaluation.

Why this file:
Runs 100% offline inside Docker on port 8080.
Serves static evaluation fixtures so the browser tests never touch the real internet.
"""

import http.server
import os
import socketserver
import threading
from pathlib import Path

PORT = 8080
FIXTURES_DIR = Path(__file__).parent / "fixtures"

_server = None
_thread = None


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(FIXTURES_DIR), **kwargs)

    def log_message(self, format, *args):
        # Suppress noisy HTTP request logging during evaluations
        pass


def start_server():
    """Starts the test server in a background daemon thread if not already running."""
    global _server, _thread
    if _server is not None:
        return

    socketserver.TCPServer.allow_reuse_address = True
    try:
        _server = socketserver.TCPServer(("127.0.0.1", PORT), QuietHandler)
        _thread = threading.Thread(target=_server.serve_forever, daemon=True)
        _thread.start()
        print(f"[TestServer] Local fixture server running on http://127.0.0.1:{PORT}")
    except OSError as e:
        print(f"[TestServer] Server already active or port busy: {e}")


ensure_server_running = start_server


def stop_server():
    """Stops the test server."""
    global _server
    if _server is not None:
        _server.shutdown()
        _server.server_close()
        _server = None


if __name__ == "__main__":
    start_server()
    print("Press Ctrl+C to stop.")
    try:
        while True:
            import time
            time.sleep(1)
    except KeyboardInterrupt:
        stop_server()
