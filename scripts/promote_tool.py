#!/usr/bin/env python3
"""Review a retained smoke receipt and update catalog runtime metadata."""
import argparse
import json
import pathlib
import re
import sys

from receipts import (
    ROOT, artifact_manifest, confined_file, file_hash, manifest_hash, read_json,
    utc_now, verify_attempt, verify_receipt, write_json, write_lock,
)


def check_smoke(root, path, receipt, spec):
    if receipt["purpose"] != "SMOKE" or receipt["fixture_id"] != spec["fixture_id"]:
        raise ValueError("Receipt does not identify a registered smoke fixture")
    if receipt["result"] != "PASS":
        return
    if receipt["tool_version"] != spec["version"] or receipt["license_ref"] != spec["license_ref"]:
        raise ValueError("Receipt does not match the reviewed version and license scope")
    if not {"provider.json", "result.json"}.issubset(receipt["output_artifact_paths"]):
        raise ValueError("Promotion requires a provider fingerprint manifest and oracle result")
    provider = read_json(path.parent / "provider.json")
    if not isinstance(provider, dict) or set(provider) != set(spec["packages"]) or any(
        not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{64}", value) for value in provider.values()
    ):
        raise ValueError("Invalid installed package fingerprint manifest")
    if receipt["tool_commit_or_hash"] != "sha256:" + manifest_hash(provider):
        raise ValueError("Tool fingerprint does not match the package manifest")
    source = (root / spec["fixture"]).parent
    expected_inputs = {"inputs/" + name: checksum for name, checksum in artifact_manifest(source, spec["inputs"]).items()}
    if manifest_hash(expected_inputs) != receipt["input_hash"]:
        raise ValueError("Staged inputs do not match the current owned fixture")
    for name in ("result.json", "stdout.log"):
        if read_json(path.parent / name) != spec["expected"]:
            raise ValueError("Retained output does not match the current fixture oracle")


def append_learning(root, case, receipt, reference):
    path = case / "LEARNING_DELTA.json"
    if path.is_symlink():
        raise ValueError("Unsafe learning delta path")
    slug = receipt["target_slug"]
    delta = read_json(path) if path.exists() else {
        "schema_version": 1, "target_slug": slug, "assessment": "PENDING",
        "no_change_reason": None, "items": [],
    }
    if delta.get("schema_version") != 1 or delta.get("target_slug") != slug or not isinstance(delta.get("items"), list):
        raise ValueError("Invalid learning delta")
    item_id = "smoke-" + reference["sha256"][:20]
    if any(item["id"] == item_id for item in delta["items"]):
        return False
    tool, result = receipt["tool_id"], receipt["result"]
    item = {
        "id": item_id, "capability_id": tool + "-smoke", "kind": "METHOD" if result == "PASS" else "FAILURE",
        "proposer": "runtime-promote-tool", "status": "CANDIDATE",
        "summary": f"{tool} {receipt['tool_version']} returned {result} on the owned smoke fixture.",
        "context": f"{receipt['fixture_id']} on {receipt['host_fingerprint']}",
        "limitations": receipt["residual_gap"], "evidence": [reference], "fixture_receipt": reference,
        "fixture_result": result, "license_review": "PASS" if receipt["license_decision"] == "APPROVED" else "PENDING",
        "privacy_review": "PASS",
    }
    delta["items"].append(item)
    delta.update(assessment="ASSESSED", no_change_reason=None)
    write_json(path, delta)
    return True


def promote(receipt_path, *, reviewed, root=ROOT):
    if not reviewed:
        raise ValueError("Promotion requires explicit --review acknowledgment")
    root = root.resolve()
    relative = receipt_path.resolve().relative_to(root).as_posix()  # resolve both: Windows 8.3 short names
    parts = pathlib.PurePosixPath(relative).parts
    if len(parts) < 5 or parts[0] != "investigations" or parts[2] != "receipts":
        raise ValueError("Use a retained receipt under investigations/<slug>/receipts/")
    path = confined_file(root, relative)
    case = root / "investigations" / parts[1]
    registry = root / "registry"
    with write_lock(registry), write_lock(case):
        receipt_hash = file_hash(path)
        receipt = verify_receipt(path)
        if receipt["target_slug"] != parts[1]:
            raise ValueError("Receipt target does not match investigation")
        reference = {"path": relative, "sha256": receipt_hash}
        tool = receipt["tool_id"]
        spec = read_json(registry / "smoke_tools.json")[tool]
        check_smoke(root, path, receipt, spec)
        register = read_json(confined_file(case, "GAP_REGISTER.json"))
        if register.get("target_slug") != receipt["target_slug"]:
            raise ValueError("Gap register target does not match receipt")
        attempts = [attempt for gap in register["items"] if gap["id"] == receipt["gap_id"]
                    for attempt in gap["attempts"] if attempt.get("receipt") == path.relative_to(case).as_posix()]
        if len(attempts) != 1:
            raise ValueError("Receipt must match exactly one recorded gap attempt")
        verify_attempt(case, attempts[0], receipt["target_slug"], receipt["gap_id"])
        catalog_path = registry / "tools.json"
        catalog = read_json(catalog_path)
        records = [row for row in catalog["entries"] if row["id"] == tool]
        if len(records) != 1:
            raise ValueError("Tool must have exactly one catalog record")
        row = records[0]
        old = row.copy()
        if receipt["result"] == "PASS":
            if row["runtime_status"] not in {"NOT_RUN", "SMOKE_PASSED", "VERIFIED"}:
                raise ValueError("Review the existing runtime status before applying this receipt")
            if row["runtime_status"] == "NOT_RUN":
                row["runtime_status"] = "SMOKE_PASSED"
            if row.get("smoke_receipt") != reference:
                row.update(smoke_receipt=reference, promoted_at=utc_now())
            row.update(pin=spec["version"], license_review="APPROVED")
            row.pop("runtime_blocker", None)
        else:
            row["runtime_blocker"] = {"reason": receipt["residual_gap"], "receipt": reference}
        # Write the idempotent learning record first so a retry can finish an interrupted promotion.
        candidate_added = append_learning(root, case, receipt, reference)
        if row != old:
            write_json(catalog_path, catalog)
    return {"tool_id": tool, "runtime_status": row["runtime_status"], "result": receipt["result"],
            "receipt": reference, "learning_candidate_added": candidate_added,
            "reason": receipt["residual_gap"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", required=True, type=pathlib.Path)
    parser.add_argument("--review", action="store_true", help="Acknowledge scope, license and evidence review")
    args = parser.parse_args()
    try:
        result = promote(args.receipt, reviewed=args.review)
        print(json.dumps(result, indent=2))
        return 0 if result["result"] == "PASS" else 2
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
