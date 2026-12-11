"""Entry point: run with `python main.py`."""

import subprocess
import sys
from pathlib import Path

if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    sys.exit(subprocess.call([sys.executable, "-m", "streamlit", "run", "app.py",
                              "--server.headless", "false"], cwd=root))
