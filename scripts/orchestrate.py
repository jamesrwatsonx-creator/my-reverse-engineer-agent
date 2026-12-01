#!/usr/bin/env python3
"""Sketch of multi-provider orchestrator.

Loads a GAP_REGISTER.json, selects the highest-priority smoke-passed or verified tool
for each open gap, and emits a rebuild_kit.json summary. Does not execute tools itself;
it only plans the adapter calls and collects existing receipts.
"""
import argparse
import json
from pathlib import Path

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--slug", required=True)
    p.add_argument("--investigations", default="investigations")
    args = p.parse_args()

    reg_path = Path(args.investigations) / args.slug / "GAP_REGISTER.json"
    if not reg_path.exists():
        print(f"No gap register at {reg_path}")
        return

    reg = json.loads(reg_path.read_text())
    kit = {
        "schema_version": 1,
        "target_slug": args.slug,
        "recovered_pieces": [],
        "recommended_alternatives": [],
        "wiring_notes": ["OpenRouter / API endpoints", "agent skills", "independent fixtures"],
        "residual_unknowns": [],
        "adapter_commands": []
    }

    for item in reg.get("items", []):
        if item.get("disposition") in ("OPEN", "TEST"):
            route = item.get("route_id", "unknown")
            kit["adapter_commands"].append({
                "gap_id": item.get("id"),
                "route": route,
                "suggested_adapter": f"adapters/{route}_adapter.py",
                "status": item.get("functional_status", "NOT_RUN")
            })
            if item.get("knowledge_status") in ("UNKNOWN", "BLOCKED"):
                kit["residual_unknowns"].append(item.get("id"))

    out = Path(args.investigations) / args.slug / "rebuild_kit.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(kit, indent=2) + "\n")
    print(f"Wrote rebuild kit to {out}")

if __name__ == "__main__":
    main()
