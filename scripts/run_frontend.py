"""
Convenience launcher for the Market Analyzer Streamlit frontend.
"""

import os
import sys
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.core.config import settings

if __name__ == "__main__":
    app_path = ROOT / "frontend" / "streamlit" / "app.py"
    cmd = [
        sys.executable,
        "-m",
        "streamlit",
        "run",
        str(app_path),
        "--server.port",
        str(settings.FRONTEND_PORT),
        "--server.address",
        settings.BACKEND_HOST,
        "--server.headless",
        "true",
    ]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT)
    subprocess.run(cmd, env=env)
