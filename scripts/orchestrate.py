#!/usr/bin/env python3
"""Run reviewed local smoke adapters in gap-route order and write a rebuild kit."""
import argparse
import json
import pathlib
import subprocess
import sys

from gap_engine import audit, case_path, load_routes, nonempty
from promote_tool import check_smoke
from receipts import ROOT, confined_file, file_hash, read_json, verify_attempt, verify_equivalence, verify_receipt, write_json, write_lock

WIRING_NOTES = {
    "openrouter": "Use an approved OpenRouter model route behind a separate adapter if inference is required. Record the model pin, data scope, budget and response receipts before use.",
    "apis": "Implement versioned contracts against owned mocks or approved sandboxes. Retain normal and failure scenarios and held-out comparisons.",
    "agent_skills": "Expose only the scoped adapter commands and receipt outputs. Gate execution, validate tool and fixture pins, and retain the evidence references in the case.",
}


def eligible_providers(root, tool_ids, tools, specs):
    for tool in tool_ids:
        row = tools[tool]
        if tool not in specs or row["runtime_status"] not in {"VERIFIED", "SMOKE_PASSED"} or row.get("runtime_blocker"):
            continue
        spec = specs[tool]
        try:
            if row.get("license_review") != "APPROVED" or row.get("pin") != spec["version"]:
                continue
            reference = row["smoke_receipt"]
            receipt_path = confined_file(root, reference["path"])
            if file_hash(receipt_path) != reference["sha256"]:
                continue
            receipt = verify_receipt(receipt_path)
            if (receipt["tool_id"], receipt["result"]) != (tool, "PASS"):
                continue
            check_smoke(root, receipt_path, receipt, spec)
        except (OSError, ValueError, KeyError, TypeError):
            continue
        yield {
            "tool_id": tool, "url": row["url"], "version": spec["version"], "smoke_receipt": reference,
            "scope": "Candidate for independent reconstruction. Review target compatibility and license separately.",
        }


def invoke(root, slug, gap_id, tool, spec, approval_ref, node_modules):
    adapter = confined_file(root, "adapters/" + spec["adapter"])
    fixture = confined_file(root, spec["fixture"])
    argv = [
        sys.executable, str(adapter), "--slug", slug, "--gap-id", gap_id,
        "--fixture", str(fixture), "--approval-ref", approval_ref,
    ]
    if spec["node"] and node_modules:
        argv.extend(("--node-modules", str(node_modules.resolve())))
    try:
        process = subprocess.run(argv, cwd=root, capture_output=True, text=True, timeout=90)
        report = json.loads(process.stdout)
        case = case_path(root, slug)
        prefix = case.relative_to(root).as_posix() + "/receipts/"
        if not report["receipt"].startswith(prefix):
            raise ValueError("Adapter receipt is outside the case")
        path = confined_file(root, report["receipt"])
        receipt = verify_receipt(path)
        if (receipt["target_slug"], receipt["gap_id"], receipt["tool_id"], receipt["fixture_id"], receipt["purpose"]) != (
            slug, gap_id, tool, spec["fixture_id"], "SMOKE"
        ):
            raise ValueError("Unexpected adapter receipt identity")
        if process.returncode != {"PASS": 0, "FAIL": 1, "BLOCKED": 2}[receipt["result"]]:
            raise ValueError("Exit code and adapter receipt result differ")
        if report["result"] != receipt["result"]:
            raise ValueError("Adapter report and receipt result differ")
        if receipt["result"] == "PASS":
            check_smoke(root, path, receipt, spec)
        reference = {"path": report["receipt"], "sha256": file_hash(path)}
        return {"result": receipt["result"], "reason": receipt["residual_gap"], "receipt": reference}
    except (OSError, ValueError, TypeError, KeyError, subprocess.TimeoutExpired) as exc:
        return {"result": "ERROR", "reason": f"Adapter did not return a verifiable receipt ({type(exc).__name__})."}


def evidence_summary(case, register):
    recovered, residual = [], []
    slug = register["target_slug"]
    for gap in register["items"]:
        gap_id = gap["id"]
        knowledge, functional = gap["knowledge_status"], gap["functional_status"]
        common = {"gap_id": gap_id, "feature_id": gap["feature_id"], "obligation_id": gap["obligation_id"],
                  "scope": gap["allowed_scope"], "knowledge_status": knowledge}
        if knowledge in {"OBSERVED", "DOCUMENTED"} and gap["evidence"]:
            recovered.append({**common, "classification": knowledge, "evidence": gap["evidence"]})
        held_out = []
        if functional == "PASS" and gap["evidence"]:
            for attempt in gap["attempts"]:
                if not isinstance(attempt, dict) or attempt.get("result") != "PASS":
                    continue
                try:
                    receipt = verify_attempt(case, attempt, slug, gap_id)
                    if receipt["purpose"] == "HELD_OUT_EQUIVALENCE":
                        verify_equivalence(receipt, gap)
                        held_out.append({"path": attempt["receipt"], "sha256": attempt["receipt_sha256"]})
                except (OSError, ValueError, TypeError):
                    continue
            if held_out:
                recovered.append({**common, "classification": "VERIFIED_ALTERNATIVE",
                                  "acceptance": gap["acceptance"], "evidence": gap["evidence"], "receipts": held_out})
        if knowledge in {"UNKNOWN", "BLOCKED", "INFERRED"} or not held_out:
            residual.append({**common, "functional_status": functional, "disposition": gap["disposition"],
                             "residual": gap["residual"]})
    return recovered, residual


def orchestrate(slug, approval_ref=None, node_modules=None, *, root=ROOT):
    root = root.resolve()
    case = case_path(root, slug)
    register_ref = case.relative_to(root).as_posix() + "/GAP_REGISTER.json"
    register_path = confined_file(root, register_ref)
    routes, tools = load_routes(root)
    specs = read_json(root / "registry/smoke_tools.json")
    register = read_json(register_path)
    if register.get("target_slug") != slug or register.get("assessment") not in {"ASSESSED", "NO_GAPS"}:
        raise ValueError("The selected investigation needs a scoped gap assessment")
    gaps = register["items"]
    if not isinstance(gaps, list) or any(
        not isinstance(gap, dict) or not nonempty(gap.get("id")) or gap.get("route_id") not in routes for gap in gaps
    ) or len({gap["id"] for gap in gaps}) != len(gaps):
        raise ValueError("Gap IDs and routes must be valid and unambiguous")
    if register["assessment"] == "NO_GAPS" and (gaps or not nonempty(register.get("no_gaps_reason"))):
        raise ValueError("NO_GAPS requires an empty register and rationale")

    alternatives, execution = [], []
    for gap in gaps:
        if gap.get("disposition") not in {"OPEN", "TEST"}:
            continue
        gap_id = gap["id"]
        record = {"gap_id": gap_id, "route_id": gap["route_id"]}
        if gap.get("limitation") == "restricted":
            execution.append({**record, "result": "BLOCKED", "reason": "Restricted lane. Scope a separate independent fixture."})
            continue
        candidates = list(eligible_providers(root, routes[gap["route_id"]]["tools"], tools, specs))
        alternatives.extend({"gap_id": gap_id, **candidate} for candidate in candidates)
        if not candidates:
            execution.append({**record, "result": "BLOCKED", "reason": "No eligible provider with a reviewed smoke receipt."})
            continue
        tool = candidates[0]["tool_id"]
        record["tool_id"] = tool
        if not approval_ref or not approval_ref.strip():
            execution.append({**record, "result": "DEFERRED", "reason": "No explicit local smoke approval reference."})
            continue
        execution.append({**record, **invoke(root, slug, gap_id, tool, specs[tool], approval_ref, node_modules)})

    with write_lock(case):
        register = read_json(register_path)
        recovered, residual = evidence_summary(case, register)
        understanding_path = case / "product_understanding.json"
        understanding = read_json(understanding_path) if understanding_path.exists() else None
        kit = {
            "schema_version": 1, "target_slug": slug, "recovered_pieces": recovered,
            "recommended_alternatives": alternatives, "wiring_notes": WIRING_NOTES, "residual_unknowns": residual,
            "execution": execution,
            "receipts": [entry["receipt"] for entry in execution if "receipt" in entry],
            "product_understanding": understanding,
            "audit": audit(register, routes, slug, root=root),
        }
        write_json(case / "rebuild_kit.json", kit)
    return kit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--slug", required=True)
    parser.add_argument("--approval-ref", help="Non-sensitive approval reference for the local smoke run")
    parser.add_argument("--node-modules", type=pathlib.Path, help="Reviewed local Node provider packages")
    args = parser.parse_args()
    try:
        kit = orchestrate(args.slug, args.approval_ref, args.node_modules)
        print(json.dumps({"kit": f"investigations/{args.slug}/rebuild_kit.json", "execution": kit["execution"],
                          "audit_valid": kit["audit"]["valid"]}, indent=2))
        return 2 if any(run["result"] in {"ERROR", "FAIL", "BLOCKED"} for run in kit["execution"]) else 0
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
