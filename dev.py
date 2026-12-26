"""Run everything without Docker: bundled Postgres + pgvector, MCP server and web app.

    python dev.py          then open http://localhost:8000
"""

import os
import secrets
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

import pgserver
import psycopg

ROOT = Path(__file__).resolve().parent


def start_database() -> tuple[pgserver.PostgresServer, str]:
    """A throwaway database with the demo data. It is reset on every start."""
    server = pgserver.get_server(tempfile.mkdtemp(prefix="hd"))
    with psycopg.connect(server.get_uri(), autocommit=True) as conn:
        for name in ("01_schema.sql", "02_seed.sql", "03_roles.sql"):
            conn.execute((ROOT / "db" / name).read_text())
    return server, server.get_uri()


def service_env(admin_uri: str, token: str, mcp_port: int) -> dict[str, str]:
    return {
        "APP_DATABASE_URL": admin_uri.replace("postgres:@", "helpdesk_app:@"),
        "MCP_DATABASE_URL": admin_uri.replace("postgres:@", "helpdesk_mcp:@"),
        "MCP_SERVICE_TOKEN": token,
        "MCP_PORT": str(mcp_port),
        "MCP_URL": f"http://127.0.0.1:{mcp_port}/mcp",
    }


def main() -> None:
    # Stop the database and MCP server too when this process is terminated, not only on Ctrl+C.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    server, uri = start_database()
    env = {**os.environ, **service_env(uri, secrets.token_hex(16), 8001)}
    subprocess.run([sys.executable, "-m", "helpdesk.download_models"], cwd=ROOT, env=env, check=True)
    mcp = subprocess.Popen([sys.executable, "-m", "helpdesk.mcp_server"], cwd=ROOT, env=env)
    web = None
    try:
        web = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "helpdesk.api:app", "--port", "8000"], cwd=ROOT, env=env
        )
        web.wait()
    except KeyboardInterrupt:
        pass
    finally:
        for process in (web, mcp):
            if process:
                process.terminate()
                process.wait(10)
        server.cleanup()


if __name__ == "__main__":
    main()
