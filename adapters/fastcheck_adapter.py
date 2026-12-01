#!/usr/bin/env python3
"""fast-check adapter skeleton. Records presence of node and writes a receipt."""
import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--fixture", required=True)
    p.add_argument("--gap-id", required=True)
    p.add_argument("--output-dir", required=True)
    args = p.parse_args()

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    started = datetime.now(timezone.utc).isoformat()
    receipt = {
        "schema_version": 1,
        "tool_id": "fast-check",
        "tool_version": "unknown",
        "fixture_id": Path(args.fixture).name,
        "started_at": started,
        "license_decision": "PENDING",
        "evidence_label": "BLOCKED",
        "residual_gap": "node/fast-check not verified"
    }

    try:
        result = subprocess.run(["node", "--version"], capture_output=True, text=True, timeout=5)
        receipt["tool_version"] = result.stdout.strip()
        receipt["exit_code"] = result.returncode
        if result.returncode == 0:
            receipt["evidence_label"] = "DOCUMENTED"
            receipt["residual_gap"] = "property test not yet executed"
    except Exception as e:
        receipt["exit_code"] = 127
        receipt["notes"] = str(e)

    receipt["finished_at"] = datetime.now(timezone.utc).isoformat()
    receipt["host_fingerprint"] = "adapter-host"
    receipt["output_artifact_paths"] = []
    receipt["output_hashes"] = []

    receipt_path = out_dir / f"receipt-{args.gap_id}.json"
    receipt_path.write_text(json.dumps(receipt, indent=2) + "\n")
    print(f"Wrote {receipt_path}")
    sys.exit(0 if receipt.get("exit_code") == 0 else 1)

if __name__ == "__main__":
    main()
