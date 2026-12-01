#!/usr/bin/env python3
"""Promote a tool from NOT_RUN to SMOKE_PASSED after a valid receipt exists.

Does not change global defaults. Requires --review flag.
"""
import argparse
import json
import sys
from pathlib import Path
from datetime import datetime, timezone

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--receipt", required=True, help="Path to receipt JSON")
    p.add_argument("--tools", default="registry/tools.json")
    p.add_argument("--review", action="store_true", help="Explicit review acknowledgment")
    args = p.parse_args()

    if not args.review:
        print("Promotion requires --review flag", file=sys.stderr)
        sys.exit(2)

    receipt_path = Path(args.receipt)
    if not receipt_path.exists():
        print(f"Receipt not found: {receipt_path}", file=sys.stderr)
        sys.exit(1)

    receipt = json.loads(receipt_path.read_text())
    if receipt.get("exit_code", 1) != 0 or receipt.get("evidence_label") == "BLOCKED":
        print("Receipt does not represent a successful run; refusing promotion", file=sys.stderr)
        sys.exit(1)

    tools_path = Path(args.tools)
    data = json.loads(tools_path.read_text())
    tool_id = receipt["tool_id"]
    updated = False
    for entry in data.get("entries", []):
        if entry.get("id") == tool_id:
            entry["runtime_status"] = "SMOKE_PASSED"
            entry["last_receipt"] = str(receipt_path)
            entry["promoted_at"] = datetime.now(timezone.utc).isoformat()
            updated = True
            break

    if not updated:
        print(f"Tool id {tool_id} not found in catalog", file=sys.stderr)
        sys.exit(1)

    tools_path.write_text(json.dumps(data, indent=2) + "\n")
    print(f"Promoted {tool_id} to SMOKE_PASSED (receipt: {receipt_path})")

if __name__ == "__main__":
    main()
