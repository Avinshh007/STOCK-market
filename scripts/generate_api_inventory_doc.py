"""
R1 Milestone: Generate detailed API Inventory & Migration Checkpoint Markdown Report.
"""

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

with open(PROJECT_ROOT / "data" / "api_inventory.json", "r", encoding="utf-8") as f:
    api_data = json.load(f)

with open(PROJECT_ROOT / "data" / "pre_migration_db_state.json", "r", encoding="utf-8") as f:
    db_data = json.load(f)

# Group endpoints by tag
endpoints_by_tag = {}
for ep in api_data["endpoints"]:
    tag = ep["tags"][0] if ep["tags"] else "General"
    if tag not in endpoints_by_tag:
        endpoints_by_tag[tag] = []
    endpoints_by_tag[tag].append(ep)

print(f"Total Tags/Modules: {len(endpoints_by_tag)}")
for tag, eps in endpoints_by_tag.items():
    print(f"  - {tag}: {len(eps)} endpoints")
