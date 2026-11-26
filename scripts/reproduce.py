"""Run the project flow in order, then start the Streamlit dashboard."""

from __future__ import annotations

import subprocess
import sys


def main() -> None:
    """Rebuild the profile and database, verify queries, and launch the app."""
    steps = [
        [sys.executable, "-m", "scripts.profile_data"],
        [sys.executable, "-m", "scripts.import_data"],
        [sys.executable, "-m", "scripts.crud_demo"],
        [sys.executable, "-m", "scripts.queries"],
        [sys.executable, "-m", "scripts.indexes"],
        [sys.executable, "-m", "scripts.benchmark"],
        [sys.executable, "-m", "pytest", "-q"],
        [sys.executable, "-m", "streamlit", "run", "app/dashboard.py"],
    ]
    for command in steps:
        print("\n$ " + " ".join(command), flush=True)
        subprocess.run(command, check=True)


if __name__ == "__main__":
    main()
