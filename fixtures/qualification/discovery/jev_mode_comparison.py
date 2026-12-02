"""Compare Jev off/shadow/advisory on one public requirement with a shared provider cache.

Usage: python fixtures/qualification/discovery/jev_mode_comparison.py <repo-root> <out.json> [requirement-json]
Live network and Jev usage (needs TYPESAFE_API_KEY); about 9 Jev requests per Jev mode.
"""
import json, sys, time
sys.path.insert(0, sys.argv[1] + "/scripts")
import capabilities as cap
from jev_intelligence import Decider

REQ = {"need": "javascript endpoint extraction", "kind": "tool", "mode": "reverse_engineering",
       "facets": ["javascript static analysis", "http traffic capture", "javascript constant folding"]}
if len(sys.argv) > 3:
    REQ = json.loads(sys.argv[3])
SOURCES =("local", "github", "skills_sh", "mcp_registry", "treg")
mem = cap.Memory()
out = {}
for mode in ("off", "shadow", "advisory"):
    d = Decider(mode, max_calls=12)
    t = time.monotonic()
    r = cap.discover(REQ, sources=SOURCES, decider=d, memory=mem)
    out[mode] = {"wall_ms": round((time.monotonic() - t) * 1000), "sources_selected": r["sources_selected"],
                 "queries": r["queries"], "attempts": [(a["source"], a["query"], a["status"], a["count"], a["ms"]) for a in r["attempts"]],
                 "qualified": r["qualified"], "rejected_n": len(r["rejected"]),
                 "decision": r["composition"]["decision"], "deterministic_choice": r["composition"]["deterministic_choice"],
                 "components": [c["name"] for c in r["composition"]["components"]], "uncovered": r["composition"]["uncovered_facets"],
                 "metrics": r["benchmark"]["jev"],
                 "usage": [x for x in d.log],
                 "relevance": {c["key"]: c["relevance"] for c in r["candidates"]},
                 "names": {c["key"]: (c["name"], c["summary"][:110]) for c in r["candidates"]}}
json.dump(out, open(sys.argv[2], "w", encoding="utf-8"), indent=1)
for m, v in out.items():
    print(m, "wall", v["wall_ms"], "src", v["sources_selected"], "q", v["queries"], "qualified", len(v["qualified"]),
          "rejected", v["rejected_n"], "decision", v["decision"], "(det", v["deterministic_choice"] + ")", "components", v["components"],
          "uncovered", v["uncovered"])
    print("  metrics", json.dumps(v["metrics"]))
    print("  attempts", v["attempts"])
