"""Acquire complete REA JavaScript application Evidence and prove it is complete.

REA 7.0.0 may deliver a budget summary (complete Evidence retained in a private
cache) when --detail is omitted. This module requests complete delivery, keeps
the exact stdout bytes, classifies the record structurally and asks REA itself
to re-admit the saved file, which re-derives the Evidence semantic identifier.
Anything else is rejected and never stored as rea.json.
"""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from jev_intelligence import subprocess_env

ROOT = Path(__file__).resolve().parents[1]
OPERATION = "analyze_javascript_application"
PREDICATE = "rea.javascript-application-analysis"
EVIDENCE_ID = re.compile(r"ev_[0-9a-f]{64}")
DIGEST_ROWS = 50


def qualified_version(root=ROOT):
    """Single source of truth: the reviewed pin on the rea catalog entry."""
    catalog = json.loads((root / "registry" / "tools.json").read_text(encoding="utf-8"))
    return next(t for t in catalog["entries"] if t["id"] == "rea").get("pin")


def run_bytes(argv, timeout):
    return subprocess.run(argv, capture_output=True, timeout=timeout, shell=False, check=False, env=subprocess_env())


def classify(data):
    """Return None for a complete analysis record, else the reason it is not one."""
    if not isinstance(data, dict):
        return "malformed: not a JSON object"
    if "error" in data or ("code" in data and "evidence_id" not in data):
        return "rea-error"
    if "delivery" in data or {"summary", "evidence_bundle"} <= set(data) or data.get("predicate_type") == "rea.analysis-view":
        return "budget-summary: complete Evidence was not delivered inline"
    if data.get("operation") != OPERATION or data.get("predicate_type") != PREDICATE:
        return "wrong-operation"
    if not isinstance(data.get("evidence_id"), str) or not EVIDENCE_ID.fullmatch(data["evidence_id"]):
        return "missing-evidence-id"
    result = data.get("normalized_result")
    graph = result.get("graph") if isinstance(result, dict) else None
    if not isinstance(graph, dict) or not isinstance(graph.get("nodes"), list) or not isinstance(graph.get("edges"), list):
        return "missing-application-graph"
    if "semantic_graph" in result and not isinstance(result["semantic_graph"], dict):
        return "malformed-semantic-graph"
    return None


def coverage(view_summary):
    """Copy REA's own coverage facts; truncation and omission are reported, never inferred."""
    cov = view_summary.get("coverage", {})
    app, sem = cov.get("application", {}), cov.get("semantic", {})
    truncated = bool(app.get("truncated") or sem.get("truncated") or app.get("omitted_count")
                     or sem.get("omitted_nodes") or sem.get("omitted_relations"))
    return {"application": {k: app.get(k) for k in ("status", "truncated", "omitted_count")},
            "semantic": {k: sem.get(k) for k in ("status", "truncated", "omitted_nodes", "omitted_relations")},
            "truncation_reported": truncated}


def verify_with_rea(exe, path, evidence_id, run, timeout):
    """REA re-reads the file and re-derives the semantic identifier; tampering is refused."""
    request = {"source": {"kind": "evidence-file", "path": str(Path(path).resolve()), "evidence_id": evidence_id},
               "view": {"kind": "summary"}}
    with tempfile.TemporaryDirectory(prefix="rea-verify-") as d:
        req = Path(d) / "request.json"
        req.write_text(json.dumps(request), encoding="utf-8")
        proc = run([exe, "inspect-analysis-view", str(req), "--json", "--no-retain"], timeout)
    try:
        view = json.loads(proc.stdout.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return None, "REA verification output was not JSON"
    result = view.get("normalized_result") if isinstance(view, dict) else None
    if proc.returncode or not isinstance(result, dict):
        return None, "REA refused the saved Evidence: " + str(view.get("code") if isinstance(view, dict) else proc.returncode)
    if result.get("parent_digest") != evidence_id[3:] or result.get("parent_operation") != OPERATION:
        return None, "REA verification identity mismatch"
    return result.get("summary", {}), None


def digest(record, rel_path, sha256):
    """Compact, provenance-linked view for concurrent workers. Values are untrusted target data."""
    result = record["normalized_result"]
    graph, sem = result["graph"], result.get("semantic_graph") or {}
    endpoints = [{"node_id": n["node_id"], "value": o["properties"].get("value"),
                  "resolution": o["properties"].get("resolution"), "mechanism": o["properties"].get("mechanism")}
                 for n in graph["nodes"] if n.get("kind") == "endpoint"
                 for o in n.get("observations", [])[:1] if isinstance(o.get("properties"), dict)]
    functions = [{"label": n.get("label"), "node_id": n["node_id"]}
                 for n in sem.get("nodes", []) if n.get("kind") == "function"]
    return {"evidence_id": record["evidence_id"], "operation": OPERATION, "path": rel_path, "sha256": sha256,
            "delivery": "COMPLETE", "untrusted_target_content": True,
            "counts": {"graph_nodes": len(graph["nodes"]), "graph_edges": len(graph["edges"]),
                       "semantic_nodes": len(sem.get("nodes", [])), "semantic_relations": len(sem.get("relations", [])),
                       "semantic_unknowns": len(sem.get("unknowns", []))},
            "endpoints": endpoints[:DIGEST_ROWS], "endpoints_omitted": max(0, len(endpoints) - DIGEST_ROWS),
            # Partial endpoints keep REA's expression text; they are not resolved URLs.
            "unresolved_endpoints": sum(1 for e in endpoints if e["resolution"] != "exact"),
            "functions": functions[:DIGEST_ROWS], "functions_omitted": max(0, len(functions) - DIGEST_ROWS),
            "trace_query_shape": {"seed": {"kind": "semantic-node", "node_id": "<semantic node_id>"},
                                  "direction": "forward-influence | backward-provenance | callers | ownership"}}


def acquire(artifact, evidence_dir, *, exe, run=None, timeout=900, root=ROOT):
    """Return a receipt. status REVIEW_REQUIRED only with verified complete Evidence at rea.json."""
    run = run or run_bytes
    evidence_dir = Path(evidence_dir)
    receipt = {"status": "FAIL", "functional_equivalence_verified": False, "evidence_delivery": "NONE"}
    pin = qualified_version(root)
    try:
        version = run([exe, "--version"], 30).stdout.decode("utf-8", "replace").strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {**receipt, "status": "BLOCKED", "reason": "REA version probe failed: " + type(exc).__name__}
    receipt["rea_version"] = version
    if version != pin:
        return {**receipt, "status": "BLOCKED",
                "reason": f"REA {version or 'unknown'} is not the qualified version {pin}; requalify before use."}
    cmd = [exe, "analyze-javascript-application", str(Path(artifact).resolve()),
           "--detail", "complete", "--json", "--no-retain"]
    receipt["command"] = ["rea", *cmd[1:]]
    try:
        proc = run(cmd, timeout)
    except subprocess.TimeoutExpired:
        return {**receipt, "reason": f"Timed out after {timeout}s; a Windows npm shim may leave the analyzer running."}
    except OSError as exc:
        return {**receipt, "reason": "REA could not start: " + type(exc).__name__}
    receipt.update(exit_code=proc.returncode, stdout_sha256=hashlib.sha256(proc.stdout).hexdigest(),
                   stderr_sha256=hashlib.sha256(proc.stderr or b"").hexdigest())
    try:
        data = json.loads(proc.stdout.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        data = None
    problem = "REA exited " + str(proc.returncode) if proc.returncode else classify(data)
    if problem:
        receipt["reason"] = problem
        if isinstance(data, dict):
            receipt["rea_error"] = {k: data.get(k) for k in ("code", "category", "retryable") if k in data}
            details = data.get("details") if isinstance(data.get("details"), dict) else {}
            if "partial_observation_delivery" in details:
                receipt["partial_observation"] = "REA reported a partial observation; it is not captured as complete Evidence."
        if proc.stdout:
            evidence_dir.mkdir(parents=True, exist_ok=True)
            (evidence_dir / "rea.rejected.out").write_bytes(proc.stdout)
            receipt["rejected_output"] = "rea.rejected.out"
        if problem.startswith("budget-summary"):
            receipt["evidence_delivery"] = "SUMMARY_ONLY"
        return receipt
    evidence_dir.mkdir(parents=True, exist_ok=True)
    candidate = evidence_dir / "rea.candidate.json"
    candidate.write_bytes(proc.stdout)  # exact bytes: the hash covers what REA emitted
    summary, problem = verify_with_rea(exe, candidate, data["evidence_id"], run, 120)
    if problem:
        os.replace(candidate, evidence_dir / "rea.rejected.out")
        return {**receipt, "reason": problem, "rejected_output": "rea.rejected.out"}
    final = evidence_dir / "rea.json"
    os.replace(candidate, final)
    sha = hashlib.sha256(proc.stdout).hexdigest()
    return {**receipt, "status": "REVIEW_REQUIRED", "evidence_delivery": "COMPLETE",
            "evidence": "evidence/rea.json", "sha256": sha, "bytes": len(proc.stdout),
            "evidence_id": data["evidence_id"], "operation": OPERATION,
            "verification": {"method": "rea inspect-analysis-view re-admission", "parent_digest_matches_evidence_id": True},
            "analysis_coverage": coverage(summary),
            "digest": digest(data, "evidence/rea.json", sha),
            "reason": "Complete verified Evidence; provider output still requires evidence-contract and scope review."}
