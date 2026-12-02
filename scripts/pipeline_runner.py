#!/usr/bin/env python3
"""Pipeline runner for my-reverse-engineer-agent.

Five-phase sequence:
1. scaffold   - create investigation directory and manifest
2. parallel   - analyze a reviewed local artifact and supplied observation concurrently
3. research   - second-pass open-source search for each committed gap; collision detection
4. post       - discarded-data, simultaneous-steps, outside-workflow mining
5. kit        - emit rebuild_kit.json with receipts, feature options, pre-mortems

REA and research do NOT start simultaneously. Research waits for the first
committed findings so it can detect overlaps before the build phase.
"""

from __future__ import annotations

import argparse
import json
import hashlib
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path


INVESTIGATIONS = Path(__file__).resolve().parents[1] / "investigations"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def phase_scaffold(slug: str, target: str) -> Path:
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        raise ValueError("Invalid investigation slug")
    inv = INVESTIGATIONS / slug
    if inv.exists():
        raise ValueError("Investigation already exists; preserve existing evidence and use the documented resume workflow")
    inv.mkdir(parents=True, exist_ok=True)
    (inv / "evidence").mkdir(exist_ok=True)
    (inv / "receipts").mkdir(exist_ok=True)
    manifest = {
        "slug": slug,
        "target": target,
        "started_at": utc_now(),
        "phases_completed": [],
        "gaps": [],
        "collisions": [],
        "feature_options": [],
        "efficiency_improvements": [],
        "ux_consolidation_options": [],
    }
    path = inv / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2))
    return inv


def phase_parallel(inv: Path, target: str, artifact: Path | None = None,
                   observation: Path | None = None) -> dict:
    """Run a reviewed local REA input and consume a supplied authorized observation.

    URL acquisition remains an agent responsibility. No automatic installation,
    network probing, or assumption that an arbitrary URL is a CLI artifact.
    """
    def write_receipt(name, result):
        path = inv / "receipts" / (name + ".json")
        path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        return result

    def run_rea():
        result = {"status": "BLOCKED", "functional_equivalence_verified": False}
        if artifact is None:
            result["reason"] = "Supply a reviewed, authorized local JavaScript application artifact via --rea-artifact; URL observation requires the agent's authorized browser workflow."
            return write_receipt("rea", result)
        exe = shutil.which("rea")
        if not exe:
            result["reason"] = "Installed REA executable unavailable; no automatic installation."
            return write_receipt("rea", result)
        if not artifact.exists():
            result["reason"] = "Local artifact does not exist."
            return write_receipt("rea", result)
        cmd = [exe, "analyze-javascript-application", str(artifact.resolve()), "--json"]
        result["command"] = cmd
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            result["exit_code"] = proc.returncode
            if proc.returncode != 0:
                result.update(status="FAIL", reason="REA returned a nonzero exit code")
            else:
                data = json.loads(proc.stdout)
                if not isinstance(data, dict) or not data:
                    raise ValueError("Expected nonempty JSON object")
                # JSON is a candidate evidence artifact, not a verified finding.
                path = inv / "evidence" / "rea.json"
                path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
                result.update(status="REVIEW_REQUIRED", evidence=str(path.relative_to(inv)),
                              sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                              reason="Provider output requires evidence-contract and scope review")
        except (OSError, subprocess.TimeoutExpired, ValueError) as exc:
            result.update(status="FAIL", reason=type(exc).__name__)
        return write_receipt("rea", result)

    def run_understanding():
        result = {"status": "BLOCKED"}
        if observation is None:
            result["reason"] = "No authorized observation supplied; target URL alone is not product evidence."
            return write_receipt("product_understanding", result)
        try:
            data = json.loads(observation.read_text(encoding="utf-8"))
            from observation_understanding import build_understanding_from_observation
            understanding = build_understanding_from_observation(data)
            source = inv / "evidence" / "observation.json"
            source.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
            path = inv / "product_understanding.json"
            path.write_text(json.dumps(understanding, indent=2) + "\n", encoding="utf-8")
            result.update(status="REVIEW_REQUIRED", evidence=str(source.relative_to(inv)),
                          sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                          output=str(path.relative_to(inv)),
                          reason="Existing form-oriented classifier is advisory; broader product analysis remains agent work.")
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            result.update(status="FAIL", reason=type(exc).__name__)
        return write_receipt("product_understanding", result)

    results = {}
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = {pool.submit(run_rea): "rea", pool.submit(run_understanding): "product_understanding"}
        for future in as_completed(futures):
            name = futures[future]
            try:
                results[name] = future.result()
            except Exception as exc:
                results[name] = write_receipt(name, {"status": "FAIL", "reason": type(exc).__name__})
    results["product_evolution"] = write_receipt("product_evolution", {
        "status": "BLOCKED", "reason": "Historical source investigation is not implemented in this runner."
    })
    return results


def phase_research(inv: Path, manifest: dict) -> list:
    """Phase 3: second-pass research. Search for open-source partial implementations
    of each committed gap. Detect collisions with already-committed findings."""
    findings = []
    gaps = manifest.get("gaps", [])
    for gap in gaps:
        capability = gap.get("capability", "")
        # Search GitHub code for the capability (free, no API key needed for public search).
        entry = {
            "gap_id": gap.get("id"),
            "capability": capability,
            "candidates": [],
            "collision": None,
        }
        try:
            proc = subprocess.run(
                ["gh", "search", "code", capability, "--limit", "5", "--json", "repository,path"],
                capture_output=True, text=True, timeout=60,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                entry["candidates"] = json.loads(proc.stdout)
        except Exception as exc:
            entry["search_error"] = str(exc)
        # Collision check: does a candidate overlap a committed finding's surface?
        committed_surfaces = {f.get("surface") for f in manifest.get("committed_findings", [])}
        for cand in entry["candidates"]:
            repo = cand.get("repository", {}).get("nameWithOwner", "")
            if repo in committed_surfaces:
                entry["collision"] = {"repo": repo, "action": "merge_review_required"}
                manifest.setdefault("collisions", []).append(entry["collision"])
                break
        findings.append(entry)
    return findings


def phase_post_research(inv: Path, manifest: dict) -> dict:
    """Phase 4: mine discarded data, simultaneous-step opportunities, outside workflows."""
    evidence_dir = inv / "evidence"
    discarded = []
    simultaneous = []
    outside = []
    # Read any REA evidence files present.
    for ef in evidence_dir.glob("*.json"):
        try:
            data = json.loads(ef.read_text())
        except Exception:
            continue
        # Discarded-signal mining: fields logged but never consumed.
        unknowns = data.get("unknowns", [])
        for u in unknowns:
            discarded.append({"source": ef.name, "signal": u, "consumer": None})
        # Simultaneous-step: sequential flows where both results are needed to decide.
        flows = data.get("flows", [])
        for flow in flows:
            steps = flow.get("steps", [])
            if len(steps) >= 2:
                simultaneous.append({"flow": flow.get("id"), "steps": [s.get("name") for s in steps], "collapse_candidate": True})
    # Outside-workflow: check product_understanding.json if present.
    pu_path = inv / "product_understanding.json"
    if pu_path.exists():
        try:
            pu = json.loads(pu_path.read_text())
            outside = pu.get("related_apps_and_jobs", [])
        except Exception:
            pass
    return {"discarded_signals": discarded, "simultaneous_steps": simultaneous, "outside_workflows": outside}


def phase_kit(inv: Path, manifest: dict, parallel_results: dict, research: list, post: dict) -> Path:
    """Phase 5: emit rebuild_kit.json bundling everything."""
    kit = {
        "slug": manifest["slug"],
        "target": manifest["target"],
        "generated_at": utc_now(),
        "phase_results": {"parallel": parallel_results, "research": research, "post_research": post},
        "gaps": manifest.get("gaps", []),
        "collisions": manifest.get("collisions", []),
        "feature_options": manifest.get("feature_options", []),
        "efficiency_improvements": manifest.get("efficiency_improvements", []),
        "ux_consolidation_options": manifest.get("ux_consolidation_options", []),
        "status": "PARTIAL",
        "functional_equivalence_verified": False,
        "pre_mortem_required": True,
        "review_gate": "human_required_before_build_phase",
    }
    intelligence = parallel_results.get("concurrent_intelligence", {})
    if intelligence.get("advisory"):
        advisory_path = Path(intelligence["advisory"])
        if advisory_path.is_file() and advisory_path.resolve().is_relative_to(inv.resolve()):
            kit["advisory_intelligence"] = json.loads(advisory_path.read_text(encoding="utf-8"))
    # Attach pre-mortem placeholders for each feature option.
    for feat in kit["feature_options"]:
        if isinstance(feat, dict) and "pre_mortem" not in feat:
            feat["pre_mortem"] = "assumption_that_would_kill_this_in_six_months: TBD"
    for eff in kit["efficiency_improvements"]:
        if isinstance(eff, dict) and "pre_mortem" not in eff:
            eff["pre_mortem"] = "assumption_that_would_kill_this_in_six_months: TBD"
    path = inv / "rebuild_kit.json"
    path.write_text(json.dumps(kit, indent=2))
    manifest["phases_completed"].append("kit")
    manifest["status"] = "PARTIAL"
    manifest["functional_equivalence_verified"] = False
    manifest["kit_emitted_at"] = utc_now()
    (inv / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return path


def main():
    if sys.argv[1:] == ["--demo"]:
        from demo_runtime import run
        raise SystemExit(run())
    parser = argparse.ArgumentParser(description="Run a bounded partial investigation pipeline")
    parser.add_argument("--slug", required=True, help="Investigation slug")
    parser.add_argument("--target", required=True, help="Target application or URL")
    parser.add_argument("--rea-artifact", type=Path, help="Reviewed authorized local JavaScript application artifact")
    parser.add_argument("--observation", type=Path, help="Reviewed sanitized observation JSON")
    parser.add_argument("--native-artifact", type=Path, help="Authorized local PE/ELF/Mach-O artifact")
    parser.add_argument("--previous-native-artifact", type=Path, help="Authorized previous version for structural comparison")
    parser.add_argument("--intelligence-config", type=Path, help="Operator-approved concurrent semantic worker configuration")
    args = parser.parse_args()

    inv = phase_scaffold(args.slug, args.target)
    print(f"[1/5] scaffolded {inv}")

    native = None
    if args.native_artifact:
        from native_inspection import inspect, compare
        try:
            native = compare(args.previous_native_artifact,args.native_artifact) if args.previous_native_artifact else inspect(args.native_artifact)
            (inv / "evidence" / "native.json").write_text(json.dumps(native,indent=2),encoding="utf-8")
        except (ImportError,ValueError,OSError,RuntimeError,AttributeError) as exc:
            native = {"status":"BLOCKED","reason":type(exc).__name__}
    if args.intelligence_config:
        from concurrent_intelligence import run as run_intelligence
        config = json.loads(args.intelligence_config.read_text(encoding="utf-8"))
        initial_observation = json.loads(args.observation.read_text(encoding="utf-8")) if args.observation else None
        if native is not None:
            initial_observation = {"observation":initial_observation,"native":native}
        with ThreadPoolExecutor(max_workers=2) as pool:
            intelligence = pool.submit(run_intelligence, inv, args.target, config, observation=initial_observation)
            parallel = phase_parallel(inv, args.target, args.rea_artifact, args.observation)
            parallel["concurrent_intelligence"] = intelligence.result()
    else:
        parallel = phase_parallel(inv, args.target, args.rea_artifact, args.observation)
    if native is not None:
        parallel["native_inspection"] = native
    print(f"[2/5] parallel REA + understanding: { {k: v.get('status') for k, v in parallel.items()} }")

    manifest = json.loads((inv / "manifest.json").read_text())
    research = phase_research(inv, manifest)
    print(f"[3/5] research second pass: {len(research)} gaps searched, {len(manifest.get('collisions', []))} collisions")

    post = phase_post_research(inv, manifest)
    print(f"[4/5] post-research: {len(post['discarded_signals'])} discarded signals, {len(post['simultaneous_steps'])} collapse candidates")

    kit_path = phase_kit(inv, manifest, parallel, research, post)
    print(f"[5/5] rebuild kit emitted: {kit_path}")
    print("PARTIAL: review required; no functional equivalence claimed.")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
