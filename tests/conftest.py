"""Real Postgres + pgvector, real MCP server, real embeddings. Only the LLM is scripted."""

import os
import socket
import subprocess
import sys
import time

import psycopg
import pytest

from dev import ROOT, service_env, start_database

_server, _admin = start_database()
with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    _port = s.getsockname()[1]
# Set before any helpdesk module is imported, because settings are read at import.
os.environ.update(service_env(_admin, "test-token", _port), MONDAY_API_TOKEN="")


@pytest.fixture(scope="session")
def admin_db():
    with psycopg.connect(_admin, autocommit=True) as conn:
        yield conn


@pytest.fixture(scope="session", autouse=True)
def services():
    from helpdesk import rag

    process = subprocess.Popen([sys.executable, "-m", "helpdesk.mcp_server"], cwd=ROOT)
    for _ in range(100):
        try:
            socket.create_connection(("127.0.0.1", _port), 0.2).close()
            break
        except OSError:
            time.sleep(0.1)
    else:
        raise RuntimeError("MCP server did not start")
    rag.ingest()
    yield
    process.terminate()
    process.wait(10)
    _server.cleanup()
