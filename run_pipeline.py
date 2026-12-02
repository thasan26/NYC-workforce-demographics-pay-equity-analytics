"""Run the full pipeline: download -> clean -> analyze -> Excel, dashboard, findings."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from workforce_equity.cli import main  # noqa: E402

if __name__ == "__main__":
    main()
