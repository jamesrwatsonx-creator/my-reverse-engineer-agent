"""Capability discovery, evaluation and composition for the concurrent runtime.

Universal contract for four modes (reverse engineer, reconstruct, improve, new outcome).
Discovery is free and read-only. External metadata is untrusted data: it never authorizes tool use,
installation or spending. Jev (jev_intelligence.Decider) advises on typed choices; deterministic
policy gates decide. A discovered resource is a reconstruction option, never evidence that a target
uses it. Acquisition and execution stay with human authorization and the existing adapter runtime.
"""
from __future__ import annotations
import argparse
from concurrent.futures import ThreadPoolExecutor
import getpass
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import threading
import time
from urllib.parse import quote, urlencode, urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from jev_intelligence import Decider, KEY_ENV, subprocess_env  # noqa: E402

MODES = ("reverse_engineer", "reconstruct", "improve", "new_outcome")
KINDS = ("tool", "api", "skill", "mcp_server", "library", "model", "data")
UA = "rea-workbench-capability-discovery"
MAX_BYTES = 2_000_000
QUERY = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ,.+#-]{1,79}")
INSTRUCTION_LIKE = re.compile(
    r"ignore (all |any )?(previous|prior)|system prompt|you must|reach for|install\.sh|\| *(sh|bash)\b|"
    r"run (this|the following)|paste (your|the) (key|token)|api[_ -]?key|password", re.I)

# group, status, implementation. DELEGATED = existing workbench infrastructure performs it;
# INTERFACE = callable here but refuses by policy; PLANNED = not implemented.
CONTRACT = {
    "discover_capabilities": ("discovery", "IMPLEMENTED", "capabilities.discover"),
    "discover_local_capabilities": ("discovery", "IMPLEMENTED", "capabilities.discover_local_capabilities"),
    "inspect_capability": ("discovery", "IMPLEMENTED", "capabilities.inspect_capability"),
    "discover_alternatives": ("discovery", "IMPLEMENTED", "capabilities.discover_alternatives"),
    "evaluate_candidates": ("intelligence", "IMPLEMENTED", "capabilities.evaluate_candidates"),
    "rank_candidates": ("intelligence", "IMPLEMENTED", "capabilities.rank_candidates"),
    "compose_capabilities": ("intelligence", "IMPLEMENTED", "capabilities.compose_capabilities"),
    "detect_capability_gaps": ("intelligence", "IMPLEMENTED", "capabilities.compose_capabilities (uncovered facets)"),
    "verify_functional_suitability": ("qualification", "DELEGATED", "adapters/adapter_runtime.py fixture receipts via scripts/orchestrate.py"),
    "verify_cost": ("qualification", "IMPLEMENTED", "capabilities.verify_cost"),
    "verify_compatibility": ("qualification", "IMPLEMENTED", "capabilities.verify_compatibility (host runtimes only)"),
    "audit_capability": ("qualification", "IMPLEMENTED", "capabilities.audit_capability (untrusted-content and status audit)"),
    "plan_acquisition": ("acquisition_execution", "IMPLEMENTED", "capabilities.plan_acquisition (plan only, never run)"),
    "acquire_capability": ("acquisition_execution", "INTERFACE", "capabilities.acquire_capability refuses; a human or reviewed adapter acquires"),
    "qualify_capability": ("acquisition_execution", "DELEGATED", "scripts/orchestrate.py + scripts/promote_tool.py with independent review"),
    "execute_authorized_tool": ("acquisition_execution", "DELEGATED", "adapters/adapter_runtime.py (approval reference, receipts)"),
    "normalize_evidence": ("evidence_orchestration", "IMPLEMENTED", "capabilities.candidate / scripts/rea_evidence.py digest"),
    "record_execution_receipt": ("evidence_orchestration", "IMPLEMENTED", "capabilities.record_receipt; adapter receipts for executions"),
    "publish_findings": ("evidence_orchestration", "IMPLEMENTED", "capabilities.coordinator_task -> concurrent_intelligence findings"),
    "route_followup_tasks": ("evidence_orchestration", "IMPLEMENTED", "capabilities.coordinator_task followups"),
    "benchmark_capabilities": ("learning_maintenance", "IMPLEMENTED", "capabilities.discover benchmark (latency, availability, Jev agreement)"),
    "remember_capability_outcomes": ("learning_maintenance", "IMPLEMENTED", "capabilities.Memory"),
    "revalidate_capabilities": ("learning_maintenance", "IMPLEMENTED", "capabilities.revalidate_capabilities"),
    "retire_or_replace_capability": ("learning_maintenance", "IMPLEMENTED", "capabilities.retire_or_replace_capability"),
}


# ---- sanitization -------------------------------------------------------------------------------

def private_terms(extra=()):
    """Terms that must never leave the machine in a discovery query."""
    terms = {getpass.getuser(), Path.home().name, os.getenv(KEY_ENV), *extra}
    return sorted({t.strip().lower() for t in terms if isinstance(t, str) and len(t.strip()) >= 3})


def public_query(text, private=()):
    """Short plain text only: no paths, URLs, emails, keys, identifiers or private terms."""
    q = " ".join(str(text).split())
    if not QUERY.fullmatch(q):
        raise ValueError("Discovery query must be short plain public text")
    low = q.lower()
    if any(t in low for t in private) or re.search(r"[0-9a-f]{16,}", low):
        raise ValueError("Discovery query contains private or identifying content")
    return q


def untrusted(text, limit=300):
    return " ".join(re.sub(r"[\x00-\x1f\x7f]", " ", str(text or "")).split())[:limit]


def terms(text):
    # shortcut: suffix stripping, not a real stemmer; Jev's coverage review is the semantic layer.
    return {re.sub(r"(ions?|ing|ed|ers?|s)$", "", w) or w for w in re.findall(r"[a-z0-9]+", str(text).lower()) if len(w) >= 3}


STOP = {"the", "and", "for", "from", "with", "into", "using", "via", "that", "this", "its", "are", "any", "all"}


def narrower(q):
    """Shorter word subsets of an already public query, for sources that AND every word (GitHub)."""
    kw = list(dict.fromkeys(w for w in re.findall(r"[A-Za-z0-9+#.-]+", q) if len(w) >= 3 and w.lower() not in STOP))
    core = [w for w in kw if w in sorted(kw, key=len, reverse=True)[:2]]  # two most specific words, original order
    out = ([" ".join(kw[:3])] if len(kw) > 3 else []) + ([" ".join(core)] if len(kw) > 2 else [])
    return [x for x in dict.fromkeys(out) if x.lower() != q.lower()]


def requirement(data, private=()):
    """Normalize a worker's requirement. Raises on private or malformed content."""
    if isinstance(data, str):
        data = {"need": data}
    need = public_query(data.get("need", ""), private)
    facets = [public_query(f, private) for f in (data.get("facets") or [need])][:6]
    queries = [public_query(q, private) for q in (data.get("queries") or [need])][:4]
    kind = data.get("kind") if data.get("kind") in KINDS else None
    mode = data.get("mode") if data.get("mode") in MODES else "reconstruct"
    return {"need": need, "facets": facets, "queries": list(dict.fromkeys(queries)), "kind": kind, "mode": mode,
            "track": str(data.get("track") or "construction"), "depth": int(data.get("depth") or 0)}


# ---- normalization ------------------------------------------------------------------------------

def candidate(source, kind, ident, name, summary, url=None, *, version=None, execution_usd=None, cost_model="unknown",
              requires=(), signals=None, status="active", repository=None, endpoint=""):
    summary = untrusted(summary)
    repo = None
    if repository:
        p = urlparse(str(repository).replace("git+", "").removesuffix(".git"))
        parts = [x for x in p.path.split("/") if x]
        if p.hostname in {"github.com", "www.github.com"} and len(parts) >= 2:
            repo = ("github.com/" + parts[0] + "/" + parts[1]).lower()
    return {"key": source + ":" + str(ident), "source": source, "kind": kind, "id": str(ident),
            "name": untrusted(name, 160), "summary": summary, "url": url, "version": version,
            "repository": repo, "cost": {"discovery_usd": 0, "execution_usd": execution_usd, "model": cost_model},
            "requires": list(requires), "signals": signals or {}, "status": status, "also_found_in": [],
            "untrusted_content": True, "flags": ["instruction-like-text"] if INSTRUCTION_LIKE.search(summary + " " + str(name)) else [],
            "provenance": {"source": source, "endpoint": endpoint, "retrieved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}}


def get_json(url, timeout, hosts):
    with urlopen(Request(url, headers={"User-Agent": UA, "Accept": "application/json"}), timeout=timeout) as r:
        if urlparse(r.geturl()).hostname not in hosts:
            raise ValueError("Unexpected redirect host")
        raw = r.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Response exceeds limit")
    return json.loads(raw)


def number(x):
    return x if type(x) in (int, float) and math.isfinite(x) and x >= 0 else None


# ---- source adapters (verified contracts, 2026-12-02) --------------------------------------------

def search_treg(q, limit, timeout):
    # Documented open route (docs/context/interface/api.md): GET /catalog/search?q=. Calls are billed separately.
    url = "https://treg.to/catalog/search?" + urlencode({"q": q})
    rows = get_json(url, timeout, {"treg.to"})["results"]
    out = []
    for r in rows[:limit]:
        cost = r.get("cost") or {}
        out.append(candidate("treg", "api", r["id"], r.get("name") or r["id"], r.get("summary"),
                             "https://treg.to/catalog/endpoints/" + quote(r["id"], safe=""),
                             execution_usd=number(cost.get("usd")), cost_model=str(cost.get("type") or "unknown"),
                             requires=["treg account token or wallet payment; calls billed unless a verified free route"],
                             signals={"tier": r.get("tier"), "kind": r.get("kind"), "cost_note": untrusted(cost.get("note"), 200)},
                             status="superseded" if r.get("superseded_by") else "active", endpoint=url))
    return out


def search_skills(q, limit, timeout):
    # Contract of the official skills CLI (vercel-labs/skills src/sources/search.ts): every term must match.
    url = "https://skills.sh/api/search?" + urlencode({"q": q})
    rows = get_json(url, timeout, {"skills.sh", "www.skills.sh"})["skills"]
    return [candidate("skills_sh", "skill", r["id"], r.get("name") or r["id"], "Agent skill from " + str(r.get("source")),
                      "https://skills.sh/" + r["id"], execution_usd=0, cost_model="local-instructions",
                      requires=["review SKILL.md and scripts before install"], signals={"installs": r.get("installs"), "metadata": "name-only"},
                      repository="https://github.com/" + str(r.get("source")), endpoint=url) for r in rows[:limit]]


def search_mcp(q, limit, timeout):
    # Official registry OpenAPI (docs/reference/api/openapi.yaml): GET /v0.1/servers?search=&limit=&version=latest.
    # search is a name substring match (multi-word phrases return nothing, verified live 2026-12-02),
    # so a phrase with no hits is retried with its three longest terms.
    def fetch(text):
        return get_json("https://registry.modelcontextprotocol.io/v0.1/servers?" + urlencode({"search": text, "limit": limit, "version": "latest"}),
                        timeout, {"registry.modelcontextprotocol.io"})["servers"]
    url = "https://registry.modelcontextprotocol.io/v0.1/servers?" + urlencode({"search": q, "limit": limit, "version": "latest"})
    rows = fetch(q)
    if not rows and len(terms(q)) > 1:
        seen, words = set(), sorted(terms(q), key=lambda t: (-len(t), t))[:3]
        for t in words:  # equal share per term so the first term cannot fill the limit
            rows += [r for r in fetch(t) if r["server"]["name"] not in seen and not seen.add(r["server"]["name"])][:math.ceil(limit / len(words))]
    out = []
    for row in rows[:limit]:
        s = row["server"]
        meta = (row.get("_meta") or {}).get("io.modelcontextprotocol.registry/official") or {}
        packages = s.get("packages") or []
        remote = bool(s.get("remotes")) and not packages
        runtimes = sorted({p.get("runtimeHint") or p.get("registryType") for p in packages if isinstance(p, dict)} - {None})
        out.append(candidate("mcp_registry", "mcp_server", s["name"], s.get("title") or s["name"], s.get("description"),
                             s.get("websiteUrl") or "https://registry.modelcontextprotocol.io/v0.1/servers/" + quote(s["name"], safe="") + "/versions/latest",
                             version=s.get("version"), execution_usd=None if remote else 0,
                             cost_model="hosted-remote" if remote else "local-package",
                             requires=["runtime: " + r for r in runtimes] + (["remote endpoint terms and pricing"] if remote else []),
                             status=meta.get("status", "unknown"), repository=(s.get("repository") or {}).get("url"), endpoint=url))
    return out


def gh(args, timeout):
    exe = shutil.which("gh")
    if not exe:
        raise RuntimeError("GitHub CLI unavailable")
    p = subprocess.run([exe, *args], capture_output=True, text=True, encoding="utf-8", timeout=timeout,
                       shell=False, env=subprocess_env())
    if p.returncode:
        raise RuntimeError("GitHub request failed")
    return json.loads(p.stdout)


def search_github(q, limit, timeout):
    # Repository search ANDs every word: phrases of four or more words were EMPTY live (2026-12-02),
    # so an empty phrase is retried with at most two shorter subsets of its own words.
    used = q
    for used in [q, *narrower(q)]:
        rows = gh(["search", "repos", "--limit", str(limit), "--json",
                   "fullName,description,url,stargazersCount,updatedAt,isArchived", "--", used + " is:public"], timeout)
        if rows:
            break
    return [candidate("github", "library", r["fullName"], r["fullName"], r.get("description"), r["url"], execution_usd=0,
                      cost_model="source-code", requires=["review source before use"],
                      signals={"stars": r.get("stargazersCount"), "updated": r.get("updatedAt"), **({"narrowed_query": used} if used != q else {})},
                      status="archived" if r.get("isArchived") else "active", repository=r["url"], endpoint="gh search repos")
            for r in rows]


def skill_description(c, timeout):
    """skills.sh rows carry only a name: read the public SKILL.md description from the skill's own GitHub repository."""
    repo = c["repository"].split("github.com/", 1)[1]
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
        raise ValueError("Unexpected repository")
    if gh(["api", "repos/" + repo], timeout).get("visibility") != "public":
        raise ValueError("Skill source repository is not public")
    name = c["id"].rsplit("/", 1)[-1].lower()
    paths = [t["path"] for t in gh(["api", "repos/" + repo + "/git/trees/HEAD?recursive=1"], timeout)["tree"] if t["path"].lower().endswith("skill.md")]
    path = next((x for x in paths if ("/" + x.lower()).endswith("/" + name + "/skill.md")), None) or (paths[0] if paths == ["SKILL.md"] else None)
    if not path:
        raise ValueError("SKILL.md not found")
    import base64
    text = base64.b64decode(gh(["api", "repos/" + repo + "/contents/" + quote(path)], timeout)["content"])[:4000].decode("utf-8", "replace")
    m = re.search(r"^description:\s*[>|]?-?\s*(.+)$", text, re.M)
    if not m:
        raise ValueError("No description")
    return untrusted(m.group(1).strip("'\" "), 280)


def enrich_skills(cands, req, memory, timeout, top=5):
    """Fetch descriptions for the most relevant name-only skills so ranking does not judge on a name alone."""
    thin = sorted((c for c in cands if c["signals"].get("metadata") == "name-only" and c["repository"]),
                  key=lambda c: (-lexical_score(req, c), c["key"]))[:top]

    def one(c):
        hit = memory.cached("skill_md", c["id"])
        try:
            desc = hit[0] if hit else skill_description(c, timeout)
        except (RuntimeError, ValueError, KeyError, TypeError, OSError, subprocess.TimeoutExpired):
            return
        memory.store("skill_md", c["id"], [desc])
        c["summary"] = untrusted("Agent skill: " + desc)
        c["signals"]["metadata"] = "SKILL.md"
        if INSTRUCTION_LIKE.search(c["summary"]) and "instruction-like-text" not in c["flags"]:
            c["flags"].append("instruction-like-text")
    if thin:
        with ThreadPoolExecutor(max_workers=len(thin)) as pool:
            list(pool.map(one, thin))


def search_npm(q, limit, timeout):
    url = "https://registry.npmjs.org/-/v1/search?" + urlencode({"text": q, "size": limit})
    out = []
    for o in get_json(url, timeout, {"registry.npmjs.org"})["objects"][:limit]:
        pkg = o["package"]
        links = pkg.get("links") or {}
        out.append(candidate("npm", "library", pkg["name"], pkg["name"], pkg.get("description"), links.get("npm"),
                             version=pkg.get("version"), execution_usd=0, cost_model="local-package",
                             requires=["runtime: node"], signals={"monthly_downloads": (o.get("downloads") or {}).get("monthly")},
                             repository=links.get("repository"), endpoint=url))
    return out


def search_huggingface(q, limit, timeout):
    url = "https://huggingface.co/api/models?" + urlencode({"search": q, "limit": limit, "sort": "downloads", "direction": -1})
    return [candidate("huggingface", "model", m["id"], m["id"], " ".join([str(m.get("pipeline_tag") or "")] + [t for t in m.get("tags", [])[:6] if ":" not in t]),
                      "https://huggingface.co/" + m["id"], execution_usd=0, cost_model="local-weights",
                      requires=["local inference runtime and hardware"], signals={"downloads": m.get("downloads"), "likes": m.get("likes")},
                      status="gated" if m.get("gated") else "active", endpoint=url) for m in get_json(url, timeout, {"huggingface.co"})[:limit]]


SOURCES = {
    "treg": {"search": search_treg, "kinds": {"api", "data", "model"}, "doc": "https://treg.to/llms.txt",
             "execution_credentials": "treg login or X-Treg-Token; per-call billing (free credit is not permanent free access)"},
    "skills_sh": {"search": search_skills, "kinds": {"skill"}, "doc": "https://github.com/vercel-labs/skills"},
    "mcp_registry": {"search": search_mcp, "kinds": {"mcp_server", "tool", "api"}, "doc": "https://registry.modelcontextprotocol.io/docs"},
    "github": {"search": search_github, "kinds": {"library", "tool", "skill", "mcp_server", "model", "data"}, "doc": "gh search repos"},
    "npm": {"search": search_npm, "kinds": {"library", "tool", "mcp_server"}, "doc": "https://github.com/npm/registry/blob/main/docs/REGISTRY-API.md"},
    "huggingface": {"search": search_huggingface, "kinds": {"model", "data"}, "doc": "https://huggingface.co/docs/hub/api"},
}
# Not implemented: PyPI has no search API; Smithery's registry returned HTTP 500 anonymously (2026-12-02).


# ---- local discovery ------------------------------------------------------------------------------

_inventory = None
_inventory_lock = threading.Lock()


def local_inventory():
    """Names and short descriptions only; no paths leave this function."""
    global _inventory
    with _inventory_lock:
        if _inventory is not None:
            return _inventory
        items = []
        for e in json.loads((ROOT / "registry/tools.json").read_text(encoding="utf-8"))["entries"]:
            items.append(("catalog", e["id"], e.get("purpose", ""), e.get("runtime_status")))
        for d in importlib.metadata.distributions():
            items.append(("python-package", d.metadata["Name"], d.metadata.get("Summary") or "", "installed"))
        home = Path.home() / ".claude"
        for skill in list((home / "skills").glob("*/SKILL.md")) + list((home / "plugins").glob("**/skills/*/SKILL.md"))[:800]:
            head = skill.read_text(encoding="utf-8", errors="replace")[:1500]
            m = re.search(r"^description:\s*(.+)$", head, re.M)
            items.append(("agent-skill", skill.parent.name, m.group(1) if m else "", "installed"))
        for cfg in (Path.home() / ".claude.json", ROOT / ".mcp.json"):
            try:
                data = json.loads(cfg.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            for name in (data.get("mcpServers") or {}):
                items.append(("mcp-server", name, "configured MCP server", "configured"))
        try:
            from agent_worker import executable
            p = subprocess.run([executable("npm"), "ls", "-g", "--depth=0", "--json"], capture_output=True, text=True,
                               encoding="utf-8", timeout=30, shell=False, env=subprocess_env())
            for name in json.loads(p.stdout or "{}").get("dependencies", {}):
                items.append(("npm-global", name, "globally installed npm package", "installed"))
        except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired):
            pass
        _inventory = items
        return items


def discover_local_capabilities(req, limit=8, verified_keys=()):
    want = terms(" ".join([req["need"], *req["facets"], *req["queries"]]))
    out = []
    for origin, name, summary, status in local_inventory():
        overlap = len(want & terms(name + " " + summary))
        key = f"local:{origin}:{name}"
        if overlap or key in verified_keys:
            version = None
            if origin == "python-package":
                try:
                    version = importlib.metadata.version(name)
                except importlib.metadata.PackageNotFoundError:
                    continue
            kind = {"python-package": "library", "agent-skill": "skill", "mcp-server": "mcp_server"}.get(origin, "tool")
            c = candidate("local", kind, origin + ":" + name, name, summary, None, execution_usd=0, cost_model="already-available",
                          version=version,
                          requires=[] if origin != "catalog" else ["catalog entry; runtime status " + str(status)],
                          signals={"origin": origin, "overlap": overlap, "on_path": bool(shutil.which(name)),
                                   "local_only": origin != "catalog"}, status="available")
            out.append(c)
    return sorted(out, key=lambda c: (c["key"] not in verified_keys, -c["signals"]["overlap"]))[:limit]


# ---- evaluation, ranking, gates, composition --------------------------------------------------------

RANK_DECISION = {"github": "repository_ranking", "skills_sh": "skill_ranking", "mcp_registry": "mcp_ranking", "treg": "api_ranking"}


def lexical_score(req, c):
    """Best match against the need or any single facet: covering one facet well is relevant."""
    have = terms(c["name"] + " " + c["summary"] + " " + c["id"])
    return round(max(3 * len(terms(t) & have) / max(1, len(terms(t))) for t in [req["need"], *req["facets"]]), 2)


def popularity(c):
    """Tie-breaker only (log scale); never outranks relevance."""
    sig = c["signals"]
    return round(math.log10(1 + max([v for v in (sig.get(k) for k in ("stars", "installs", "monthly_downloads", "downloads")) if number(v)] or [0])), 2)


def rank_candidates(req, cands, decider, allow_paid=False):
    """Deterministic lexical baseline; Jev may adjust relevance only.

    One batched request per 10 candidates across sources (each row keeps its source's question), at most two
    requests per run (local capabilities first, then lexical order; live runs had about 30 candidates and a shared
    budget of 12 ran out after two runs), and none for candidates the gates reject whatever their relevance.
    """
    lexical = {c["key"]: lexical_score(req, c) for c in cands}
    ask = sorted((c for c in cands if not c["signals"].get("local_only") and not audit_capability(c)
                  and verify_cost(c, allow_paid) != "PAID"),
                 key=lambda c: (c["source"] != "local", -lexical[c["key"]], -popularity(c), c["key"]))[:20]
    rows = [{"id": c["key"], "title": c["name"], "description": c["summary"], "decision": RANK_DECISION.get(c["source"], "search_relevance")}
            for c in sorted(ask, key=lambda c: (c["source"], c["key"]))]
    base = decider.score("search_relevance", {"requirement": req["need"], "facets": req["facets"]}, rows, lexical)
    for c in cands:
        thin = c["source"] == "skills_sh" and c["signals"].get("metadata") != "SKILL.md"
        # A name alone cannot show relevance: Jev may raise a name-only skill by one label at most (live overrating 2026-12-02).
        c["relevance"] = min(base[c["key"]], lexical[c["key"]] + 1) if thin else base[c["key"]]
    return sorted(cands, key=lambda c: (-c["relevance"], -popularity(c), c["key"]))


def verify_cost(c, allow_paid=False):
    usd = c["cost"]["execution_usd"]
    if usd and usd > 0 and not allow_paid:
        return "PAID"
    if c["source"] == "treg":
        return "REQUIRES_ACCOUNT_AND_BILLING"  # even listed-free routes bill when the free pool is exhausted
    if usd is None:
        return "COST_UNKNOWN"
    return "ZERO_COST" if usd == 0 else "PAID_ALLOWED"


def verify_compatibility(c):
    missing = []
    for r in c["requires"]:
        m = re.match(r"runtime: (\w+)", r)
        if m and m.group(1) in {"node", "npx", "python", "uvx", "docker"} and not shutil.which(m.group(1)):
            missing.append(m.group(1))
    return {"status": "MISSING_RUNTIME" if missing else "HOST_RUNTIME_AVAILABLE_OR_NOT_REQUIRED", "missing": missing}


def audit_capability(c):
    issues = list(c["flags"])
    if c["status"] not in {"active", "available", "unknown"}:
        issues.append("status:" + c["status"])
    return issues


def evaluate_candidates(req, cands, *, min_relevance=1.5, allow_paid=False):
    """Deterministic policy gates. Jev output cannot change these outcomes beyond relevance scores."""
    for c in cands:
        reasons = []
        cost = verify_cost(c, allow_paid)
        compat = verify_compatibility(c)
        audit = audit_capability(c)
        if c["relevance"] < min_relevance:
            reasons.append("low-relevance")
        if cost == "PAID":
            reasons.append("paid-execution")
        if audit:
            reasons += audit
        c["gate"] = {"decision": "REJECTED" if reasons else "QUALIFIED_LEAD", "reasons": reasons, "cost": cost,
                     "compatibility": compat, "execution_allowed": False, "acquisition_authorized": False,
                     "note": "Qualified lead = passed discovery gates; not functionally verified."}
    return cands


def merge_duplicates(cands, decider):
    """Same repository or same source key is one capability; record every source that found it."""
    out, by_key = [], {}
    for c in cands:
        # One repository can hold many skills or models; only libraries and servers merge by repository.
        k = (c["repository"] if c["kind"] in {"library", "mcp_server"} else None) or c["key"]
        if k in by_key:
            by_key[k]["also_found_in"].append(c["source"] + ":" + c["id"])
            continue
        by_key[k] = c
        out.append(c)
    # Ambiguous same-name candidates from different sources: Jev may judge, default keeps both.
    names = {}
    for c in out:
        names.setdefault(c["name"].lower(), []).append(c)
    for group in names.values():
        if (len(group) == 2 and group[0]["source"] != group[1]["source"]
                and not any(c["signals"].get("local_only") or audit_capability(c) for c in group)):
            a, b = group
            same = decider.choose("duplicate_detection", {"a": [a["name"], a["summary"][:200]], "b": [b["name"], b["summary"][:200]]},
                                  {"same": "same capability", "different": "different capabilities"}, "different")
            if same == "same":
                a["also_found_in"].append(b["source"] + ":" + b["id"])
                out.remove(b)
    return out


def facet_cover(facet, c):
    want = terms(facet)
    hit = len(want & terms(c["name"] + " " + c["summary"] + " " + c["id"]))
    return bool(want) and hit >= (len(want) if len(want) <= 2 else math.ceil(0.67 * len(want)))


def load_functional_receipts(case, refs):
    """Read fixture results explicitly pinned by the operator, separate from worker or provider data."""
    from receipts import confined_file, file_hash, read_json
    results = []
    for ref in refs:
        path = confined_file(case, ref["path"])
        if file_hash(path) != ref["sha256"]:
            raise ValueError("Functional receipt hash mismatch")
        result = read_json(path)
        scope = requirement({"need": result["need"], "facets": result["facets"], "kind": result.get("kind")})
        checks = result["checks"]
        if (result.get("result") != "PASS" or not result.get("version") or not result.get("candidate_key")
                or not checks or any(check["expected"] != check["actual"] for check in checks)
                or {check["facet"] for check in checks} != set(scope["facets"])):
            raise ValueError("Functional receipt must retain passing checks for every stated facet")
        results.append({**scope, "candidate_key": result["candidate_key"], "version": result["version"],
                        "receipt": {"path": ref["path"], "sha256": ref["sha256"]}})
    return results


def compose_capabilities(req, cands, decider, max_parts=4, allow_paid=False):
    verified = next((c for c in cands if c.get("functional_suitability")), None)
    if verified:
        reason = "reuse " + verified["name"] + " for the tested requirement"
        return {"decision": "reuse", "deterministic_choice": "reuse", "options": {"reuse": reason},
                "components": [{"key": verified["key"], "name": verified["name"], "url": verified["url"],
                                "facets": sorted(set(req["facets"]))}], "uncovered_facets": [],
                "functional_verification": verified["functional_suitability"], "coverage_basis": "reviewed_fixture",
                "functional_overlap": [], "runtimes": [], "dependency_note": "scope limited to the tested host and pin",
                "implementation_savings": "all requested facets passed the reviewed fixture checks",
                "performance": "not measured", "portability": "not verified", "classification": "reconstruction_method",
                "original_evidence": False, "note": "Reuse recommendation only. Integration requires a separate decision."}
    # Zero-cost default: billed or unknown-cost leads are reported but never selected unless allowed.
    usable = [c for c in cands if c["gate"]["decision"] == "QUALIFIED_LEAD" and (allow_paid or c["gate"]["cost"] == "ZERO_COST")]
    cover = {c["key"]: {f for f in req["facets"] if facet_cover(f, c)} for c in usable}
    # Lexical facet matching missed Jev-relevant leads (live 2026-12-02: REA for endpoint extraction ended in build),
    # so the most relevant leads get a per-facet coverage review; the lexical result is the fallback.
    review = sorted((c for c in usable if not c["signals"].get("local_only")),
                    key=lambda c: (-c["relevance"], -len(cover[c["key"]]), c["key"]))[:max(1, min(3, 10 // max(1, len(req["facets"]))))]
    rows = [{"id": str(i) + "|" + f, "title": f, "description": c["name"] + ": " + c["summary"][:200]}
            for i, c in enumerate(review) for f in req["facets"]]
    judged = decider.score("missing_capability", {"requirement": req["need"]}, rows,
                           {r["id"]: 3 if r["title"] in cover[review[int(r["id"].split("|")[0])]["key"]] else 0 for r in rows})
    for i, c in enumerate(review):
        cover[c["key"]] = {f for f in req["facets"] if judged[str(i) + "|" + f] >= 2}
    single = max(usable, key=lambda c: (len(cover[c["key"]]), c["relevance"], popularity(c)), default=None)
    chosen, covered = [], set()
    while len(chosen) < max_parts:
        best = max((c for c in usable if c not in chosen), key=lambda c: (len(cover[c["key"]] - covered), c["relevance"], popularity(c)), default=None)
        if not best or not cover[best["key"]] - covered:
            break
        chosen.append(best)
        covered |= cover[best["key"]]
    uncovered = [f for f in req["facets"] if f not in covered]
    single_cover = cover[single["key"]] if single else set()
    full_single_cover = single is not None and single_cover == set(req["facets"])
    feasible = {"build": "independent implementation of every facet"}
    if single and single_cover:
        feasible["adapt"] = ("evaluate " + single["name"] + " on an owned fixture before reuse" if full_single_cover
                             else "extend " + single["name"] + " and build missing facets")
    if len(chosen) > 1 and covered != single_cover:
        feasible["compose"] = "combine " + ", ".join(c["name"] for c in chosen) + ("; build " + ", ".join(uncovered) if uncovered else "")
    fallback = "compose" if "compose" in feasible else "adapt" if "adapt" in feasible else "build"
    # Option text may name locally installed private resources. Keep it on this host.
    decision = fallback
    if not any(c["signals"].get("local_only") for c in [*chosen, *([single] if single else [])]):
        decision = decider.choose("build_adapt_reuse", {"requirement": req["need"], "facets": req["facets"],
                                                        "uncovered": uncovered}, feasible, fallback)
    if decision == "build":
        chosen, covered = [], set()
    elif decision == "adapt":
        chosen, covered = [single], single_cover
    uncovered = [f for f in req["facets"] if f not in covered]
    runtimes = sorted({r for c in chosen for r in c["requires"] if r.startswith("runtime:")})
    overlap = [[a["name"], b["name"], sorted(cover[a["key"]] & cover[b["key"]])] for i, a in enumerate(chosen)
               for b in chosen[i + 1:] if cover[a["key"]] & cover[b["key"]]]
    return {"decision": decision, "options": feasible, "deterministic_choice": fallback,
            "components": [{"key": c["key"], "name": c["name"], "url": c["url"], "facets": sorted(cover[c["key"]])} for c in chosen],
            "uncovered_facets": uncovered, "functional_overlap": overlap, "runtimes": runtimes,
            "dependency_note": "mixed runtimes increase integration cost" if len(runtimes) > 1 else "single or no runtime requirement",
            "implementation_savings": f"{len(covered)}/{len(req['facets'])} facets estimated from candidate metadata",
            "performance": "not measured", "portability": "host runtimes checked only",
            "classification": "reconstruction_method", "original_evidence": False,
            "note": "Proposed method only. A discovered library is not evidence that the original target uses it."}


# ---- memory, receipts, inspection -------------------------------------------------------------------

class Memory:
    """Outcomes and a discovery cache shared by concurrent tasks; one JSON file per case."""
    def __init__(self, path=None, ttl=86400):
        self.path, self.ttl, self.lock = path, ttl, threading.Lock()
        self.data = {"capabilities": {}, "queries": {}}
        if path and Path(path).is_file():
            self.data = json.loads(Path(path).read_text(encoding="utf-8"))

    def cached(self, source, query):
        with self.lock:
            hit = self.data["queries"].get(source + "|" + query.lower())
            return hit["candidates"] if hit and time.time() - hit["at"] < self.ttl else None

    def store(self, source, query, cands):
        with self.lock:
            self.data["queries"][source + "|" + query.lower()] = {"at": time.time(), "candidates": cands}

    def remember(self, run_id, cands, composition):
        chosen = {c["key"] for c in composition["components"]}
        with self.lock:
            for c in cands:
                e = self.data["capabilities"].setdefault(c["key"], {"name": c["name"], "source": c["source"], "url": c["url"], "outcomes": []})
                e.update(status=c["status"], version=c["version"])
                e["outcomes"] = (e["outcomes"] + [{"run": run_id, "gate": c["gate"]["decision"], "reasons": c["gate"]["reasons"],
                                                   "selected": c["key"] in chosen}])[-20:]

    def save(self):
        if self.path:
            from receipts import write_json
            with self.lock:
                Path(self.path).parent.mkdir(parents=True, exist_ok=True)
                write_json(Path(self.path), self.data)


def record_receipt(directory, result):
    from receipts import write_json
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / (result["run_id"] + ".json")
    write_json(path, result)
    return {"path": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def inspect_capability(c, timeout=15):
    """Re-read authoritative metadata for one candidate. Returns {status, version}."""
    s, i = c["source"], c["id"]
    if s == "treg":
        e = get_json("https://treg.to/catalog/endpoints/" + quote(i, safe=""), timeout, {"treg.to"})["endpoint"]
        return {"status": "superseded" if e.get("superseded_by") else "active", "version": None}
    if s == "mcp_registry":
        row = get_json("https://registry.modelcontextprotocol.io/v0.1/servers/" + quote(i, safe="") + "/versions/latest", timeout, {"registry.modelcontextprotocol.io"})
        return {"status": ((row.get("_meta") or {}).get("io.modelcontextprotocol.registry/official") or {}).get("status", "unknown"), "version": row["server"].get("version")}
    if s == "npm":
        return {"status": "active", "version": get_json("https://registry.npmjs.org/" + quote(i, safe="@") + "/latest", timeout, {"registry.npmjs.org"}).get("version")}
    if s == "huggingface":
        m = get_json("https://huggingface.co/api/models/" + quote(i, safe="/"), timeout, {"huggingface.co"})
        return {"status": "gated" if m.get("gated") else "active", "version": m.get("sha")}
    if s in {"github", "skills_sh"}:
        repo = c.get("repository") or ("github.com/" + i)
        p = subprocess.run([shutil.which("gh") or "gh", "api", "repos/" + repo.split("github.com/", 1)[1]], capture_output=True,
                           text=True, encoding="utf-8", timeout=timeout, shell=False, env=subprocess_env())
        if p.returncode:
            return {"status": "missing", "version": None}
        r = json.loads(p.stdout)
        return {"status": "archived" if r.get("archived") else "active", "version": r.get("pushed_at")}
    if s == "local":
        name = i.split(":", 1)[1]
        return {"status": "available" if any(n == name for _, n, _, _ in local_inventory()) else "missing", "version": None}
    raise ValueError("No inspection contract for " + s)


def revalidate_capabilities(memory, timeout=15, limit=20):
    out = {}
    for key, e in list(memory.data["capabilities"].items())[:limit]:
        source, ident = key.split(":", 1)
        try:
            now = inspect_capability({"source": source, "id": ident, "repository": None}, timeout)
        except Exception as exc:  # unavailable provider: unknown, not missing
            now = {"status": "unknown", "version": None, "error": type(exc).__name__}
        changed = now.get("version") not in (None, e.get("version"))
        out[key] = {**now, "changed": changed}
        with memory.lock:
            e["revalidated"] = {**now, "changed": changed, "at": time.time()}
    return out


def retire_or_replace_capability(key, memory, decider):
    e = memory.data["capabilities"][key]
    status = (e.get("revalidated") or {}).get("status", e.get("status"))
    fallback = "replace" if status in {"missing", "archived", "superseded", "deleted", "deprecated"} else "keep"
    verdict = decider.choose("capability_replacement", {"name": e["name"], "status": status,
                                                        "recent_gates": [o["gate"] for o in e["outcomes"][-5:]]},
                             {"keep": "keep using", "replace": "retire and discover alternatives"}, fallback)
    if fallback == "replace":
        verdict = "replace"  # an unavailable capability is never kept on advice alone
    with memory.lock:
        e["retirement"] = verdict
    return verdict


def plan_acquisition(c):
    steps = {"npm": ["npm install --ignore-scripts --prefix <isolated-dir> " + c["id"] + ("@" + c["version"] if c["version"] else "")],
             "github": ["git clone --depth 1 " + str(c["url"]) + " <isolated-dir>", "review source and pin a commit"],
             "skills_sh": ["read the skill's SKILL.md and scripts at " + str(c["url"]), "npx skills add <source> --skill <name> after review"],
             "mcp_registry": ["review server " + c["id"] + " " + str(c["version"]) + " and its package or remote endpoint", "add to the MCP client config after review"],
             "huggingface": ["download weights into an isolated cache after review of the model card"],
             "treg": ["treg login (account, billing) and confirm price before any call"],
             "local": ["already available; confirm version and fixture behavior"]}[c["source"]]
    return {"key": c["key"], "steps": steps, "authorized": False, "executed": False,
            "requires": "explicit human authorization and an isolated location; see AGENTS.md and the adapter contract"}


def acquire_capability(c, authorization_ref=None):
    return {"key": c["key"], "status": "REFUSED", "authorization_ref": authorization_ref,
            "reason": "This module never installs. Acquire through a human or a reviewed adapter after authorization."}


# ---- orchestration -----------------------------------------------------------------------------------

SOURCE_AFFINITY = {"skill": ["skills_sh", "github"], "mcp_server": ["mcp_registry", "github", "npm"],
                   "api": ["treg", "mcp_registry"], "data": ["treg", "huggingface"], "model": ["huggingface", "github"],
                   "library": ["github", "npm"], "tool": ["github", "mcp_registry", "npm"], None: ["github", "skills_sh", "mcp_registry", "treg"]}


def select_sources(req, sources, decider, max_sources=4):
    sources = [s for s in sources if s in SOURCES]
    preferred = SOURCE_AFFINITY.get(req["kind"], SOURCE_AFFINITY[None])
    base = {s: (3 if s in preferred[:2] else 2 if s in preferred else 1) for s in sources}
    if len(sources) <= max_sources:  # every requested source is queried in parallel: no decision to make
        return sorted(sources, key=lambda s: (-base[s], sources.index(s)))
    rows = [{"id": s, "title": s, "description": "kinds: " + ", ".join(sorted(SOURCES[s]["kinds"]))} for s in sources]
    scores = decider.score("source_selection", {"requirement": req["need"], "kind": req["kind"]}, rows, base)
    ranked = sorted(sources, key=lambda s: (-scores[s], sources.index(s)))
    return [s for s in ranked if scores[s] >= 1][:max_sources] or ranked[:1]


def prioritize_queries(req, decider, max_queries=2):
    base = {q: 3 - min(i, 2) for i, q in enumerate(req["queries"])}
    if len(req["queries"]) <= max_queries:  # all are run: no decision to make
        return list(req["queries"])
    scores = decider.score("query_prioritization", {"requirement": req["need"]},
                           [{"id": q, "title": q} for q in req["queries"]], base)
    return sorted(req["queries"], key=lambda q: -scores[q])[:max_queries]


def discover(req, *, sources=("local",), decider=None, memory=None, receipts_dir=None, timeout=15, limit=5,
             min_relevance=1.5, allow_paid=False, private=(), exclude=(), functional_receipts=()):
    """Run one requirement end to end. Never raises for provider failures; records them."""
    started = time.monotonic()
    decider = decider or Decider("off")
    memory = memory or Memory()
    req = requirement(req, private_terms(private))
    run_id = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + "-" + hashlib.sha256(json.dumps(req, sort_keys=True).encode()).hexdigest()[:10]
    t0 = time.monotonic()
    checks = {c["candidate_key"]: c for c in functional_receipts if
              c["need"].casefold() == req["need"].casefold() and
              c["kind"] == req["kind"] and
              {f.casefold() for f in c["facets"]} == {f.casefold() for f in req["facets"]}}
    local = discover_local_capabilities(req, verified_keys=checks) if "local" in sources else []
    attempts = [{"source": "local", "query": "(inventory)", "status": "OK" if local else "EMPTY", "count": len(local),
                 "ms": round((time.monotonic() - t0) * 1000)}] if "local" in sources else []
    chosen = select_sources(req, [s for s in sources if s != "local"], decider) if len(sources) > ("local" in sources) else []
    queries = prioritize_queries(req, decider)

    def one(source, q):
        cached = memory.cached(source, q)
        if cached is not None:
            return {"source": source, "query": q, "status": "CACHED", "count": len(cached), "ms": 0}, cached
        t = time.monotonic()
        try:
            found = SOURCES[source]["search"](q, limit, timeout)
            memory.store(source, q, found)
            status = "OK" if found else "EMPTY"
        except (TimeoutError, subprocess.TimeoutExpired) as exc:
            found, status = [], "TIMEOUT:" + type(exc).__name__
        except RuntimeError as exc:
            found, status = [], "UNAVAILABLE:" + type(exc).__name__
        except (ValueError, KeyError, TypeError) as exc:
            found, status = [], "MALFORMED:" + type(exc).__name__
        except OSError as exc:  # URLError, HTTPError, connection failures
            found, status = [], "UNAVAILABLE:" + type(exc).__name__
        return {"source": source, "query": q, "status": status, "count": len(found), "ms": round((time.monotonic() - t) * 1000)}, found

    external = []
    jobs = [(s, q) for s in chosen for q in queries]
    if jobs:
        with ThreadPoolExecutor(max_workers=min(8, len(jobs))) as pool:
            for attempt, found in pool.map(lambda j: one(*j), jobs):
                attempts.append(attempt)
                external += found
    cands = [c for c in merge_duplicates([json.loads(json.dumps(c)) for c in local + external], decider) if c["key"] not in exclude]
    enrich_skills(cands, req, memory, timeout)
    cands = evaluate_candidates(req, rank_candidates(req, cands, decider, allow_paid), min_relevance=min_relevance, allow_paid=allow_paid)
    for c in cands:
        c.pop("functional_suitability", None)
        check = checks.get(c["key"])
        gate = c["gate"]
        if (check and c["source"] == "local" and c["version"] == check["version"]
                and gate["cost"] == "ZERO_COST" and not gate["compatibility"]["missing"]
                and not (set(gate["reasons"]) - {"low-relevance"})):
            c["functional_suitability"] = {"status": "VERIFIED_ON_FIXTURE", "version": c["version"],
                                            "receipt": check["receipt"]}
    composition = compose_capabilities(req, cands, decider, allow_paid=allow_paid)
    ok = [a for a in attempts if a["status"] in {"OK", "EMPTY", "CACHED"}]
    result = {"run_id": run_id, "requirement": req, "sources_requested": list(sources), "sources_selected": chosen,
              "queries": queries, "attempts": attempts, "candidates": cands, "composition": composition,
              "qualified": [c["key"] for c in cands if c["gate"]["decision"] == "QUALIFIED_LEAD"],
              "rejected": {c["key"]: c["gate"]["reasons"] for c in cands if c["gate"]["decision"] == "REJECTED"},
              "gaps": composition["uncovered_facets"],
              "benchmark": {"total_ms": round((time.monotonic() - started) * 1000),
                            "per_source": {a["source"] + "|" + a["query"]: {"status": a["status"], "ms": a["ms"], "count": a["count"]} for a in attempts},
                            "availability": f"{len(ok)}/{len(attempts)}", "jev": decider.metrics()},
              "acquisition_plans": [plan_acquisition(c) for c in cands if c["key"] in {x["key"] for x in composition["components"]}],
              "execution_performed": False, "acquisition_performed": False, "untrusted_metadata": True}
    memory.remember(run_id, cands, composition)
    if receipts_dir:
        result["receipt"] = record_receipt(Path(receipts_dir), result)
    return result


def discover_alternatives(result, **kwargs):
    """Repeat discovery excluding what was already selected or rejected."""
    exclude = {c["key"] for c in result["candidates"]}
    return discover(result["requirement"], exclude=exclude, **kwargs)


def coordinator_task(payload, timeout, *, settings, decider, memory, receipts_dir, private=(), functional_receipts=()):
    """Discovery track for concurrent_intelligence: returns the worker response contract."""
    raw = payload.get("requirement") or {"need": payload["question"]}
    raw = {**raw, "mode": raw.get("mode") or payload.get("mode"), "track": payload.get("parent_track") or "construction"}
    req = requirement(raw, private_terms([*private, *settings.get("private_terms", [])]))
    result = discover(req, sources=tuple(settings.get("sources", ["local"])), decider=decider, memory=memory,
                      receipts_dir=receipts_dir, timeout=min(timeout, int(settings.get("timeout_seconds", 15))),
                      limit=int(settings.get("limit", 5)), min_relevance=float(settings.get("min_relevance", 1.5)),
                      allow_paid=settings.get("allow_paid") is True, functional_receipts=functional_receipts)
    ref = "discovery-runs/" + result["receipt"]["path"] if result.get("receipt") else result["run_id"]
    evidence = [e["evidence_id"] for e in payload.get("shared_evidence", [])]
    findings = []
    for c in [c for c in result["candidates"] if c["gate"]["decision"] == "QUALIFIED_LEAD"][:5]:
        findings.append({"claim": f"Candidate {c['kind']} '{c['name']}' from {c['source']} for '{req['need']}' (relevance {c['relevance']}/3, cost {c['gate']['cost']}).",
                         "classification": "DOCUMENTED", "sources": [x for x in (c["url"], ref) if x], "decision": payload["decision"],
                         "counterevidence": "Untrusted discovery metadata; functional suitability not verified; not evidence of the original implementation.",
                         "implication": "Reconstruction option pending authorized fixture qualification.", "category": "resource_candidate",
                         "capability_key": c["key"]})
    comp = result["composition"]
    qualification = comp.get("functional_verification")
    qualification_sources = ["fixture:" + qualification["receipt"]["path"]] if qualification else []
    limits = ("Reviewed fixture covers this exact requirement and version. Integration was not performed."
              if qualification else "Facet coverage estimated from metadata; test functional suitability on an owned fixture.")
    findings.append({"claim": f"Construction recommendation for '{req['need']}': {comp['decision']} ({comp['options'][comp['decision']]}); "
                              f"{comp['implementation_savings']}; uncovered: {', '.join(comp['uncovered_facets']) or 'none'}.",
                         "classification": "INFERRED", "sources": [ref, *qualification_sources] + [c["url"] for c in comp["components"] if c["url"]] + ["evidence:" + e for e in evidence],
                         "decision": payload["decision"], "counterevidence": limits,
                     "implication": "Proposed reconstruction method; recovered original behavior stays separate.", "category": "reconstruction",
                     "rejected_count": len(result["rejected"]), "provider_status": {a["source"]: a["status"] for a in result["attempts"]}})
    followups = []
    if req["depth"] < int(settings.get("max_depth", 1)):
        searched = {q.casefold() for q in result["queries"]}
        for facet in [f for f in result["gaps"] if f.casefold() not in searched][:2]:
            followups.append({"track": "discovery", "question": facet, "decision": payload["decision"],
                              "requirement": {"need": facet, "facets": [facet], "kind": req["kind"], "mode": req["mode"], "depth": req["depth"] + 1}})
    if comp["decision"] != "build" and comp["components"] and not qualification:
        followups.append({"track": "construction", "question": "Define the smallest owned fixture test for the proposed "
                          + comp["decision"] + " plan for " + req["need"] + "; do not install anything.", "decision": payload["decision"]})
    return {"findings": findings, "followups": followups}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("contract")
    d = sub.add_parser("discover")
    d.add_argument("--need", required=True)
    d.add_argument("--facet", action="append", default=[])
    d.add_argument("--query", action="append", default=[])
    d.add_argument("--kind", choices=KINDS)
    d.add_argument("--mode", choices=MODES, default="new_outcome")
    d.add_argument("--sources", default="local,github,skills_sh,mcp_registry,treg")
    d.add_argument("--jev", choices=["off", "shadow", "advisory"], default="off")
    d.add_argument("--receipts")
    a = p.parse_args()
    if a.command == "contract":
        groups = {}
        for name, (group, status, impl) in CONTRACT.items():
            groups.setdefault(group, {})[name] = {"status": status, "implementation": impl}
        print(json.dumps(groups, indent=2))
        return 0
    req = requirement({"need": a.need, "facets": a.facet or None, "queries": a.query or None, "kind": a.kind, "mode": a.mode}, private_terms())
    result = discover(req, sources=tuple(a.sources.split(",")), decider=Decider(a.jev), receipts_dir=a.receipts)
    print(json.dumps(result, indent=2))  # ASCII-safe on Windows consoles
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
