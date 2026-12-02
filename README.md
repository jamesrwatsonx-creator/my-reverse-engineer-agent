# My Reverse Engineer Agent

A reverse-engineering and reconstruction workbench. Observe an application as fully as authorized, without filtering observation through product assumptions; in parallel recover what it is for, who uses it, and what else would make it more useful. REA is one provider, not the entire system. Rebuild decisions are advisory until reviewed.

## Run the owned demo

From the repository root, with Python 3.10+:

```sh
python scripts/demo_runtime.py
```

No installation or external access is required for the HTTP fallback. The command starts an ephemeral loopback service-request form, captures real GET and POST responses, runs an evidence-fed product-understanding track alongside observation, attempts Playwright, and writes a hash-linked rebuild kit. A missing browser is recorded as BLOCKED; HTTP checks may still pass. The demo exit code reflects HTTP failures or browser FAIL, not a missing optional browser.

See [demo evidence](investigations/owned-form-demo/evidence/observation.json), [product understanding](investigations/owned-form-demo/product_understanding.json), [adapter receipt](investigations/owned-form-demo/receipts/playwright.json) and [rebuild kit](investigations/owned-form-demo/rebuild_kit.json).

## Operational today versus planned

- Operational: bounded owned form demo, HTML/HTTP observation, evidence-derived advisory classification and decisions, Playwright launch attempt, artifact hashes and handoff. Existing gap planner, orchestrator and separately qualified provider smoke fixtures remain available.
- Not demonstrated: full REA execution, general target support, browser rendering when Chromium is absent, full historical/evolution research, independent functional equivalence or automated execution of the full catalog. The demo receipt is not a catalog-promotion receipt. The older general pipeline remains experimental.
- Registry roles distinguish investigation, verification, reconstruction, integration and reference; role labels do not establish runtime readiness.

## Next steps

[Workflow](docs/WORKFLOW.md) and [Product understanding](docs/PRODUCT_UNDERSTANDING.md) govern this path. For general investigations see [agent instructions](AGENTS.md), [tool registry](registry/tools.json), [gap routes](registry/gap_routes.json), and [runtime status](docs/RUNTIME_STATUS.md). Existing documentation is retained. Build only after owner authorization.

## Concurrent intelligence candidate

Use Python 3.10+ with an operator-reviewed local JSON worker. The config contains `worker_command` (explicit argv array), `max_tasks` (default 16), `workers` (default 4), `timeout_seconds` (default 60), `scope`, `initial_context` and optional `allow_public_github_search` (default false). The worker receives the task, current evidence context, previous findings, and response instructions as JSON stdin, and returns JSON stdout. See `scripts/concurrent_intelligence.py` for the contract. Run on an existing case with `python scripts/concurrent_intelligence.py --slug example --target https://example.com --config local-config.json`, or pass `--intelligence-config local-config.json` to the bounded pipeline for a new case. Reports are preserved under the case intelligence-runs directory. No automatic installs or adoption; findings remain unreviewed. The current implementation provides dispatch-time feedback, not live in-flight agent injection. In the pipeline, verified complete REA evidence is published to the coordinator as soon as it exists: later snapshots carry a compact `shared_evidence` digest (path, SHA-256, evidence ID, counts, endpoints including unresolved ones, functions), one engineering review is queued, and each track that already ran without it gets one reconsideration task within `max_tasks`. Run `python -m unittest discover -s tests -p test_concurrent_intelligence.py -v` for the owned contract tests.

The concurrent runtime also produces a separate advisory.json with experience improvements, added features, data opportunities and resource candidates; the bounded pipeline includes this in the rebuild kit. These are unreviewed proposals, not original behavior or authorized construction. See [Product understanding](docs/PRODUCT_UNDERSTANDING.md).

## Local provider qualification (Windows PowerShell)

From this branch root: `python scripts/runtime_setup.py setup` creates .runtime-venv with pinned dependencies. Then ` ..runtime-venvScriptspython.exe scripts/runtime_setup.py doctor` checks tools. Probe each authenticated CLI with ` .\.runtime-venv\Scripts\python.exe scripts/runtime_setup.py probe --provider codex` (or claude). Probe invokes the real agent, consumes usage, and is not a live research test. No global REA or Node upgrades. Use `worker_provider` set to codex or claude in the intelligence config, `timeout_seconds` 180, and explicitly opt in to `allow_web_search` for public sanitized context only. Native inspection: `python scripts/native_inspection.py --authorized <owned-executable>` using the venv interpreter. Add `--compare <new-executable>` to compare versions. The pipeline accepts `--native-artifact` and `--previous-native-artifact`. CLI adapters are candidates until live host qualification; no clean-room guarantee. Existing MCP access is not granted to the Claude worker. Codex host MCP configuration must be reviewed before use; do not send sensitive context. No autonomous construction or verified equivalence is claimed.

REA is pinned to 7.0.0 (Node `^22.23.4 || ^24.22.1 || >=26.12.1`; qualified on Windows with Node v24.22.1, Ghidra 12.2 and OpenJDK 25). Doctor reports `rea_qualification`, `rea_node_engine`, `ghidra` and `java`. Any other installed REA version makes the pipeline record REA as BLOCKED until it is requalified. A pipeline REA receipt is `REVIEW_REQUIRED` only when `evidence_delivery` is `COMPLETE`; summaries are kept as `evidence/rea.rejected.out` with status FAIL. Qualification evidence and limitations: [docs/qualification/rea-7.0.0.json](docs/qualification/rea-7.0.0.json). Example (one command per line, compatible with Windows PowerShell 5.1):

```powershell
..runtime-venvScriptspython.exe scripts/runtime_setup.py doctor
..runtime-venvScriptspython.exe scripts/pipeline_runner.py --slug example-app --target "owned app" --rea-artifact path\to\extracted-app
```

## Capability discovery

`scripts/capabilities.py` finds existing tools, skills, MCP servers, APIs, libraries and models while an investigation or build runs. It works in four modes: reverse engineering, reconstruction, improvement, and new outcomes with no target. Enable it in the intelligence config with `"discovery": {"sources": ["local", "github", "skills_sh", "mcp_registry", "treg", "npm", "huggingface"], "jev_mode": "off|shadow|advisory", "max_depth": 1}`. Set `"mode": "new_outcome"` for an outcome-first request.

- **Requirements:** workers request discovery with a `discovery` follow-up carrying a public `requirement` (`need`, `facets`, `queries`, `kind`); open gaps add one from their public route description.
- **Search:** local capabilities are checked first, then the selected sources are searched concurrently.
- **Results:** results are normalized, ranked, gated (relevance, cost, status, untrusted content) and composed into a `reuse`, `adapt`, `compose` or `build` recommendation. They come back as findings, with bounded follow-ups for uncovered facets. Runs, receipts and outcomes are kept under the case directory.
- **Safety:** discovery is free and read-only, and queries that contain private terms, paths or identifiers are refused. Nothing is installed, configured or called: acquisition plans are never executed, and billed or unknown-cost resources are leads only, unless `allow_paid` is set.
- **Jev:** Jev only adjusts typed choices and scores, and never overrides a gate.

Standalone, one command per line:

```powershell
.\.runtime-venv\Scripts\python.exe scripts/capabilities.py contract
.\.runtime-venv\Scripts\python.exe scripts/capabilities.py discover --need "pdf table extraction" --facet "pdf table extraction" --facet "ocr scanned pages"
```

Evidence and limits: [docs/qualification/capability-discovery.json](docs/qualification/capability-discovery.json).

## Optional Jev decision experiments
Set TYPESAFE_API_KEY in the local process environment (never commit it). Set `jev_mode` to `shadow` in local intelligence config to record bounded advisory scheduling judgments without changing execution order; default off. `jev_max_calls` defaults to 3. Model alias `jev-latest` is configurable; actual returned model and usage are recorded. Only generic task IDs/types are sent for scheduling. `rank_public_candidates` is a separate callable for approved public metadata, not wired into automatic search yet. No live speed improvement or guardrail enforcement is claimed. Do not send private artifacts, credentials or private search terms. Compare latency, cost and decision quality against the same baseline before enabling action. See scripts/jev_intelligence.py.
