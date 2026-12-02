# Runtime Verification Status

The 2026-12-01 Linux smoke runs exercised these four catalog providers. The catalog references the reviewed receipts used for promotion. The rebuild kit records a separate four-provider orchestration run with a passing audit.

| Catalog tool | Status | Observed fixture result and receipt |
|---|---|---|
| fast-check 4.3.0 | `SMOKE_PASSED` | Shrunk the broken property to input 2 and passed 20 runs of the corrected property. [Receipt](../investigations/runtime-smoke/receipts/fast-check-e464vw23/receipt.json) |
| Kaitai 0.11.0 | `SMOKE_PASSED` | Compiled and invoked a parser, decoded version 7, and rejected wrong magic. [Receipt](../investigations/runtime-smoke/receipts/kaitai-uw_w9ugj/receipt.json) |
| Z3 4.15.4.0 | `SMOKE_PASSED` | Returned `sat` and `unsat` for two known constraints. [Receipt](../investigations/runtime-smoke/receipts/z3-7rohgmg1/receipt.json) |
| PM4Py 2.7.19.1 | `SMOKE_PASSED` | Discovered the two expected Start-to-Finish transitions. [Receipt](../investigations/runtime-smoke/receipts/pm4py-znrmy5v5/receipt.json) |

Daikon, k6, Locust, OpenRewrite, and TLA+ have owned fixtures and remain `NOT_RUN` in the catalog along with every other entry, including REA. The separately cataloged `kaitai-compiler` remains `NOT_RUN`. The Kaitai receipt covers the integrated compiler and JavaScript runtime under `kaitai`. [Fixture setup](../fixtures/smoke/README.md) · [Rebuild kit](../investigations/runtime-smoke/rebuild_kit.json)

From the repository root, verify fast-check after reviewing the fixture and authorizing a local run.

```sh
python -m pip install -r requirements-runtime.txt
npm install --prefix /tmp/rea-fast-check --ignore-scripts fast-check@4.3.0 pure-rand@7.0.1
python adapters/fastcheck_adapter.py --slug runtime-smoke --gap-id fast-check --fixture fixtures/smoke/fastcheck/example.js --node-modules /tmp/rea-fast-check/node_modules --approval-ref local-owned-smoke
python scripts/gap_engine.py audit --slug runtime-smoke
```

## REA 7.0.0 host qualification (2026-12-02, Windows 11)

Fixture-scoped and pending independent review. Catalog `runtime_status` stays `NOT_RUN`. Full receipt: [qualification/rea-7.0.0.json](qualification/rea-7.0.0.json). Fixtures: [fixtures/qualification/rea7](../fixtures/qualification/rea7).

| Lane | Result | Fixture observation |
|---|---|---|
| MCP session and skill alignment | VERIFIED | rea-agents 7.0.0, 274 MCP tools, skill version 63, aligned |
| Ghidra 12.2 decompilation | VERIFIED | Recovered `h=7; h=h*0x1f+c; return h^0x5a5a`, matching program output, a Python reimplementation and a Frida hook |
| Frida instrumentation | VERIFIED | Spawn, hook and resume; the hook returned 326817 for `abc`. `argv` holds arguments only |
| JS analysis and semantic trace | VERIFIED | 14-relation trace from a `semantic-node` seed; reproduced with the CLI and an inline record |
| Pipeline complete evidence | VERIFIED | `--detail complete`; exact bytes; REA re-admission; 171150 bytes (the old command saved a 12 KB summary) |
| Live delivery to tracks | VERIFIED | Product, experience, evolution, ecosystem, gauntlet, construction and engineering tasks carried the evidence (deterministic fixture worker) |
| Browser scenario, Playwright trace, OpenAPI | VERIFIED | 2 transactions; 16 trace events; 2 operations |
| Static vs observed endpoints | PARTIAL | Literal URLs match. `API + "/path"` stays unresolved, so use runtime capture as the fallback |
| Native function matching | PARTIAL | 293 symbol pairs; unnamed functions need byte or analyze_function observations |
| Jev typed decisions | VERIFIED | Live `jev-1.14.0`, 150-280 ms per request; advisory ranking and per-facet coverage review; never changed a gate; 0-4 requests per discovery run. [Receipt](qualification/jev-claude-live.json) |
| Claude CLI worker | VERIFIED_WITH_LIMITATIONS | 5 bounded live runs: structured output (schema conditionals), evidence review first, concurrent discovery, depth-1 followups; 14 defects fixed. [Receipt](qualification/jev-claude-live.json) |
| Codex CLI worker | VERIFIED_WITH_LIMITATIONS | Codex 0.173.0 on Windows accepted strict structured output and UTF-8, reviewed REA evidence and ran concurrent public catalog discovery on the owned JavaScript fixture. Investigation coverage was partial. Live Jev was blocked by a missing process credential. [Independent receipt](qualification/codex-review.json) |

The resumed Codex check reproduced the earlier metadata-only `build` recommendation for local report validation. Supplying a reviewed, case-local fixture receipt for the exact requirement and installed version changed the recommendation to `reuse`. Four known inputs passed their oracles. Integration and authenticated Jev remain open. [Resume evidence](qualification/codex-review.json)

An operator can list case-relative `{ "path", "sha256" }` entries in `discovery.functional_receipts` when running the coordinator on an existing case. Each reviewed receipt identifies the `candidate_key`, `version`, `need`, and `facets` and retains `result: "PASS"` with `checks` containing the `facet`, `expected` and `actual` outcomes. This path currently recognizes versioned installed Python distributions. A match applies only to the recorded requirement and installed version. Discovery, metadata assessment and integration keep their separate status. `discovery.requirements` accepts operator-scoped discovery requirements that enter the essential queue. Exact duplicates retain their originating decisions in `coalesced_discovery`. Distinct facets, queries and depth remain separate work.

Windows-unavailable REA lanes (process capture, GDB/Rizin, packet, signal, firmware extraction, Wakaru, pwntools) remain Linux-only. The workbench gap engine, receipts, promotion and fast-check smoke now pass on Windows and run in the windows-provider CI job (root causes and fixes in [capability-discovery.json](qualification/capability-discovery.json)).

Use the emitted receipt path for a new promotion review. See the adapter contract for the other pins and the orchestrator command. [Adapter contract](ADAPTER_CONTRACT.md)
