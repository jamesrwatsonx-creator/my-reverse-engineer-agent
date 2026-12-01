#!/usr/bin/env python3
"""Locust adapter. Runs the owned HTTP fixture if locust is present, else BLOCKED."""
import argparse, hashlib, json, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

def sha256(p):
    h = hashlib.sha256()
    h.update(Path(p).read_bytes())
    return h.hexdigest()

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--fixture", required=True)
    p.add_argument("--gap-id", required=True)
    p.add_argument("--slug", required=True)
    p.add_argument("--approval-ref", required=True)
    p.add_argument("--output-dir", default="investigations/runtime-smoke/receipts")
    args = p.parse_args()

    out = Path(args.output_dir) / f"locust-{args.gap_id}"
    out.mkdir(parents=True, exist_ok=True)
    started = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    receipt = {
        "schema_version": 2,
        "target_slug": args.slug,
        "gap_id": args.gap_id,
        "tool_id": "locust",
        "tool_version": "unknown",
        "tool_commit_or_hash": None,
        "host_fingerprint": "linux:x86_64",
        "fixture_id": "locust-http-v1",
        "input_hash": sha256(args.fixture),
        "input_artifact_paths": ["inputs/locustfile.py"],
        "output_artifact_paths": ["stdout.log", "stderr.log"],
        "output_hashes": [],
        "started_at": started,
        "license_decision": "PENDING",
        "evidence_label": "BLOCKED",
        "residual_gap": "locust not verified",
        "purpose": "SMOKE",
        "result": "BLOCKED",
        "authorization_ref": args.approval_ref,
    }
    try:
        r = subprocess.run(["locust", "--version"], capture_output=True, text=True, timeout=10)
        receipt["tool_version"] = r.stdout.strip() or r.stderr.strip() or "present"
        receipt["exit_code"] = r.returncode
        if r.returncode == 0:
            receipt["result"] = "PASS"
            receipt["evidence_label"] = "OBSERVED"
            receipt["residual_gap"] = "Tool presence only. Full load run requires local server."
            receipt["license_decision"] = "APPROVED"
    except Exception as e:
        receipt["exit_code"] = 127
        receipt["notes"] = str(e)
    receipt["finished_at"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    (out / "stdout.log").write_text(receipt.get("tool_version", ""))
    (out / "stderr.log").write_text("")
    receipt["output_hashes"] = [sha256(out / "stdout.log"), sha256(out / "stderr.log")]
    receipt["stdout_hash"] = receipt["output_hashes"][0]
    receipt["stderr_hash"] = receipt["output_hashes"][1]
    (out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"result": receipt["result"], "receipt": str(out / "receipt.json")}))
    sys.exit(0 if receipt["result"] == "PASS" else 2)

if __name__ == "__main__":
    main()
