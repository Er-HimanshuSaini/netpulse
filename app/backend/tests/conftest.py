"""Shared set-up for the tests. pytest loads this file by itself."""

import os
import socket
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

# Must be set before the app is imported, so that tests never touch real data.
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db"

import pytest
from fastapi.testclient import TestClient

from app.database import Base, engine
from app.main import app


@pytest.fixture
def client():
    """An API client with empty tables. The 60-second loop does not run."""
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return TestClient(app)


class FakeSite(BaseHTTPRequestHandler):
    """Answers /500 with status 500, /404 with status 404, and so on."""

    def do_GET(self):
        self.send_response(int(self.path.strip("/") or 200))
        self.end_headers()

    def log_message(self, *args):
        pass


@pytest.fixture
def site():
    """A small website on this machine, so tests need no internet."""
    server = HTTPServer(("127.0.0.1", 0), FakeSite)  # port 0 = any free port
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


@pytest.fixture
def closed_port():
    """An address where nothing is listening."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))  # reserved, but never listens
        yield f"127.0.0.1:{sock.getsockname()[1]}"
