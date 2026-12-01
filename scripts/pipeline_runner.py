#!/usr/bin/env python3
"""Pipeline runner for my-reverse-engineer-agent.

Five-phase sequence:
1. scaffold   - create investigation directory and manifest
2. parallel   - fire REA observation and product-understanding generator concurrently
3. research   - second-pass open-source search for each committed gap; collision detection
4. post       - discarded-data, simultaneous-steps, outside-workflow mining
5. kit        - emit rebuild_kit.json with receipts, feature options, pre-mortems

REA and research do NOT start simultaneously. Research waits for the first
committed findings so it can detect overlaps before the build phase.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path


INVESTIGATIONS = Path("investigations")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def phase_scaffold(slug: str, target: str) -> Path:
    inv = INVESTIGATIONS / slug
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


def phase_parallel(inv: Path, target: str) -> dict:
    """Phase 2: REA observation and product-understanding run concurrently."""
    results = {"rea": None, "product_understanding": None}

    def run_rea():
        # Prefer a global `rea` (npm i -g rea-agents), then npx, then record BLOCKED.
        import shutil
        out = inv / "evidence" / "rea.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        cmd = None
        if shutil.which("rea"):
            cmd = ["rea", "--help"]
        elif shutil.which("npx"):
            cmd = ["npx", "-y", "rea-agents@latest", "--help"]
        if not cmd:
            return {"status": "BLOCKED", "reason": "Neither `rea` nor `npx` found on PATH",
                    "workaround": "Install Node.js 22+ then run: npm install --global rea-agents   (or npx rea-agents setup)"}
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        # For a real investigation replace --help with the appropriate analyze-* command and target path.
        result = {"status": "ran" if proc.returncode == 0 else "FAIL",
                  "command": cmd, "exit_code": proc.returncode,
                  "stdout": proc.stdout[:1500], "stderr": proc.stderr[:1500]}
        out.write_text(json.dumps(result, indent=2) + "\n")
        return result

    def run_understanding():
        script = Path("scripts/product_understanding.py")
        if script.exists():
            proc = subprocess.run(
                [sys.executable, str(script), "--slug", inv.name, "--description", target],
                capture_output=True, text=True, timeout=120,
            )
            return {"status": "ran", "exit_code": proc.returncode, "stderr": proc.stderr[:2000]}
        return {"status": "BLOCKED", "reason": "product_understanding.py missing"}

    with ThreadPoolExecutor(max_workers=2) as pool:
        futs = {pool.submit(run_rea): "rea", pool.submit(run_understanding): "product_understanding"}
        for fut in as_completed(futs):
            key = futs[fut]
            try:
                results[key] = fut.result()
            except Exception as exc:
                results[key] = {"status": "ERROR", "error": str(exc)}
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
        "pre_mortem_required": True,
        "review_gate": "human_required_before_build_phase",
    }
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
    manifest["completed_at"] = utc_now()
    (inv / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return path


def main():
    if sys.argv[1:] == ["--demo"]:
        from demo_runtime import run
        raise SystemExit(run())
    parser = argparse.ArgumentParser(description="Run the full reverse-engineering pipeline")
    parser.add_argument("--slug", required=True, help="Investigation slug")
    parser.add_argument("--target", required=True, help="Target application or URL")
    args = parser.parse_args()

    inv = phase_scaffold(args.slug, args.target)
    print(f"[1/5] scaffolded {inv}")

    parallel = phase_parallel(inv, args.target)
    print(f"[2/5] parallel REA + understanding: { {k: v.get('status') for k, v in parallel.items()} }")

    manifest = json.loads((inv / "manifest.json").read_text())
    research = phase_research(inv, manifest)
    print(f"[3/5] research second pass: {len(research)} gaps searched, {len(manifest.get('collisions', []))} collisions")

    post = phase_post_research(inv, manifest)
    print(f"[4/5] post-research: {len(post['discarded_signals'])} discarded signals, {len(post['simultaneous_steps'])} collapse candidates")

    kit_path = phase_kit(inv, manifest, parallel, research, post)
    print(f"[5/5] rebuild kit emitted: {kit_path}")
    print("Review gate: human approval required before build phase.")


if __name__ == "__main__":
    main()
