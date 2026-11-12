"""
Streamlit Page: Global Market Context & Institutional Flow (FII/DII) Cockpit.
Forwarding wrapper for Phase 6 Cockpit.
"""

import runpy
from pathlib import Path

target_path = Path(__file__).parent / "8_🌐_Global_Cues_&_FII_DII.py"
if target_path.exists():
    runpy.run_path(str(target_path), run_name="__main__")
