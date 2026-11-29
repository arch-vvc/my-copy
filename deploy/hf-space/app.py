"""Hugging Face Space launcher.

Docker Spaces are paid and the native Streamlit SDK is gone, so this Space uses
the free Gradio SDK and simply starts the real Streamlit dashboard on port 7860,
which is the port Spaces proxy. The app code is cloned from GitHub at start-up,
so a restart (or Factory rebuild) always picks up the latest main.
"""
import os
import subprocess
import sys

REPO = os.environ.get("APP_REPO", "https://github.com/arch-vvc/my-copy.git")
REF = os.environ.get("APP_REF", "main")
DEST = os.environ.get("APP_DIR", "capstone")

if not os.path.isdir(DEST):
    subprocess.run(["git", "clone", "--depth", "1", "--branch", REF, REPO, DEST], check=True)

env = dict(os.environ, PYTHONPATH=f".{os.pathsep}src", STREAMLIT_BROWSER_GATHER_USAGE_STATS="false")
sys.exit(subprocess.call(
    [sys.executable, "-m", "streamlit", "run", "app.py",
     "--server.port=7860", "--server.address=0.0.0.0", "--server.headless=true",
     "--server.enableCORS=false", "--server.enableXsrfProtection=false"],
    cwd=DEST, env=env,
))
