"""Deterministic FIXTURE worker for capability-discovery acceptance runs. Not a reasoning model.

It turns evidence it receives into structured capability requirements and reports what reached it,
so the coordinator, discovery adapters, gates and follow-ups can be exercised reproducibly.
"""
import json
import sys

p = json.load(sys.stdin)
track, decision = p["track"], p["decision"]
evidence = p.get("shared_evidence") or []
findings, followups = [], []

if track == "engineering" and decision.startswith("Engineering evidence review"):
    e = evidence[-1]
    if e.get("unresolved_endpoints"):
        findings.append({"claim": "%d static endpoints in %s stay unresolved (constructed URLs)." % (e["unresolved_endpoints"], e["evidence_id"]),
                         "classification": "OBSERVED", "sources": ["evidence:" + e["evidence_id"]], "decision": decision,
                         "counterevidence": "Static analysis only.", "implication": "Runtime capture or better static resolution is needed."})
        followups.append({"track": "discovery", "question": "javascript endpoint extraction", "decision": "Endpoint recovery method",
                          "requirement": {"need": "javascript endpoint extraction", "kind": "tool",
                                          "facets": ["javascript static analysis", "http traffic capture", "javascript constant folding"],
                                          "queries": ["javascript static analysis", "http traffic capture"]}})
elif p.get("mode") == "new_outcome" and track == "construction" and decision == "Outcome construction approach":
    followups.append({"track": "discovery", "question": "local first markdown notes", "decision": "Notes app foundation",
                      "requirement": {"need": "local first markdown notes", "kind": "library",
                                      "facets": ["markdown editor", "local first sync", "full text search"],
                                      "queries": ["markdown editor", "local first sync", "full text search"]}})
elif track == "construction" and p["question"].startswith("Define the smallest"):
    leads = [f for f in p["findings"] if f.get("category") == "resource_candidate"]
    plans = [f for f in p["findings"] if f.get("category") == "reconstruction"]
    findings.append({"claim": "Received %d qualified leads and %d construction plans; evidence in snapshot: %s." % (
                         len(leads), len(plans), ", ".join(e["evidence_id"][:15] for e in evidence) or "none"),
                     "classification": "OBSERVED", "sources": [s for f in plans[:1] for s in f["sources"]] or ["snapshot"],
                     "decision": decision, "counterevidence": "Fixture worker; delivery check, no evaluation.",
                     "implication": "Discovery results reached the construction track."})

print(json.dumps({"findings": findings, "followups": followups}))
