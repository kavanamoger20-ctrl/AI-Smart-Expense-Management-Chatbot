"""Single-command fullstack launcher for SpendSense AI (Frontend + Backend + SQLite)."""

import os
from pathlib import Path
import socket
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
BACKEND_DIR = ROOT / "backend"
VENV_PYTHON = BACKEND_DIR / ".venv" / "Scripts" / "python.exe"
BUILD_SCRIPT = ROOT / "frontend" / "build_static.py"
STATIC_INDEX = BACKEND_DIR / "static" / "index.html"


def _find_available_port(host: str, preferred: int = 8000) -> int:
    for port in range(preferred, preferred + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            if sock.connect_ex((host, port)) != 0:
                return port
    return preferred


def main() -> None:
    if VENV_PYTHON.exists() and Path(sys.executable).resolve() != VENV_PYTHON.resolve():
        raise SystemExit(subprocess.call([str(VENV_PYTHON), str(__file__), *sys.argv[1:]]))

    if "--rebuild" in sys.argv or not STATIC_INDEX.exists():
        print("Building frontend static bundle...")
        rc = subprocess.call([sys.executable, str(BUILD_SCRIPT)], cwd=str(ROOT))
        if rc != 0:
            raise SystemExit(rc)

    host = "127.0.0.1"
    requested_port = int(os.environ.get("PORT", "8000"))
    port = _find_available_port(host, requested_port)
    if port != requested_port:
        print(f"Port {requested_port} is already in use; starting on port {port} instead.", flush=True)

    os.chdir(BACKEND_DIR)
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))

    print(f"Starting SpendSense AI Fullstack at http://{host}:{port} ...", flush=True)
    import uvicorn

    uvicorn.run("app.main:app", host=host, port=port, app_dir=str(BACKEND_DIR), reload=False)


if __name__ == "__main__":
    main()
