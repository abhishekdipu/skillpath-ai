"""Capture UI screenshots for the report with headless Chrome (light theme).

Prerequisites: data exists (`make run`), the UI is built (`make build-ui`) and the API is serving it
(`make api` -> http://127.0.0.1:8000). Then:  make screenshots
"""

from __future__ import annotations

import os
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "report" / "screenshots"
CHROME = os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
BASE = os.environ.get("SKILLPATH_URL", "http://127.0.0.1:8000")

# name -> (path, window height)
SHOTS = {
    "01_pipeline_run": ("/pipeline", 1500),
    "02_quality_gates": ("/quality", 1350),
    "03_plan_onboarding_E1001": ("/plans?emp=E1001", 2300),
    "04_schedule_change_E1001": ("/schedule?emp=E1001", 1750),
    "05_schedule_change_poc_E3003": ("/schedule?emp=E3003", 1500),
    "06_plan_promotion_E2002": ("/plans?emp=E2002", 1500),
    "07_role_based_view": ("/roles?emp=E2002", 1000),
    "08_feature_store_E2002": ("/features?emp=E2002", 1900),
    "09_api_docs": ("/docs", 1300),
}


def main() -> int:
    try:
        urllib.request.urlopen(f"{BASE}/api/health", timeout=3)
    except OSError:
        print(f"API not reachable at {BASE} - start it with `make api` (after `make build-ui`)", file=sys.stderr)
        return 1
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (path, height) in SHOTS.items():
        target = OUT / f"{name}.png"
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                        "--blink-settings=preferredColorScheme=1",          # 1 = light theme for print
                        f"--window-size=1440,{height}", "--virtual-time-budget=8000",
                        f"--screenshot={target}", f"{BASE}{path}"], capture_output=True, check=True)
        print(f"✓ {target.relative_to(ROOT)}  ({target.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
