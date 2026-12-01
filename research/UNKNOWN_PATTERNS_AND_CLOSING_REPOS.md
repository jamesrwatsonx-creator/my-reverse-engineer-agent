# Recurring Unknown Patterns Across Real REA Runs

Compiled from independent test reports and showcase case studies of official REA (morluto/rea) across Electron apps, native binaries, JavaScript bundles, and APKs. The goal: identify what REA consistently cannot resolve, find the pattern, and name the free local repos that close each gap.

## The source runs

| Target | Scale | Key numbers | Source |
| --- | --- | --- | --- |
| REA's own npm package (self-analysis) | Large JS | 15,124 findings, 47,158 unknowns, 2,529 limitations, 234 MB evidence JSON | CellCog independent run |
| Electron notes-exporter demo | Small Electron | 1.3s, 44 unknowns remained in relationship graph | Community write-up |
| Real Electron app (NateCue) | 16 core files | 4,973 unknowns from 153 KB source; 0 preload entrypoints reported (source had 2) | Hackernoon |
| Cursor SDK bundle | 2,665 JS files | Ran out of ~2 GB result budget; 132 dynamic vs 113 literal IPC channels | DevToolLab |
| Hyper terminal app.asar | Medium | 18 IPC channels, 6 native add-ons, all fuse settings found | Tencent analysis |
| DX-Ball (showcase) | Native x86 | 55 functions, 33 byte-identical, 22 not | Official showcase |
| AEGIS 2FA (showcase) | .NET | 1,077 classes read, 133/133 codes rebuilt | Official showcase |
| Notion clipboard bridge (showcase) | Electron | Traced renderer → preload → IPC → main | Official showcase |

## Pattern 1: Dynamic path and string construction

**What REA misses:** Anything built at runtime by a function call instead of a literal string. The NateCue run is the cleanest example: REA reported 0 preload entrypoints because the preload path was constructed via `getPreloadPath()` rather than written as a literal. The DevToolLab run missed 132 dynamic IPC channel operations out of 245 total.

**Why:** Static syntax analysis only follows what is literally present in the AST. Dynamic construction, template literals with variables, and computed property access are invisible to it.

**Repos that close it:**
- **wakaru** — decompiles bundled/transpiled output back to readable modules, recovering the construction logic
- **restringer** — reconstructs encoded and dynamically-built strings
- **webcrack** — unpacks webpack/browserify bundles into individual modules so dynamic requires become visible

## Pattern 2: Runtime registration vs static syntax

**What REA misses:** What is registered, reached, or enforced only when the program actually executes. The CellCog self-run's own limitation text: "Electron relationships are derived from inert syntax; runtime registration, reachability, defaults, and enforcement remain unproven." The SystemDesign Academy run found 18 channels but zero of 8 reply-back sends and miscounted windows.

**Why:** Static analysis sees declarations, not executions. Anything that depends on control flow, conditional loading, or runtime state is out of reach.

**Repos that close it:**
- **rr** — deterministic execution replay; re-run the exact same execution and inspect what actually registered
- **PANDA** — whole-system recording and replay for deeper runtime capture
- **Frida** (already in REA) — but only when authorized; the gap is automated session setup, not the tool itself

## Pattern 3: Result budget truncation

**What REA misses:** Large graphs get cut. The Hackernoon run produced 744 limitations, 365 of which said "Expanded application relationships exceed the parent's result budget." The DevToolLab run hit the 2 GB ceiling mid-scan. The NateCue full-project scan died at 27% of files.

**Why:** Evidence output is bounded by memory and token budgets. Coverage stops being complete without the agent noticing the boundary moved.

**Repos that close it:**
- **binary-refinery** — carve and process binary data at scale in the shell, outside REA's budget
- **fq** — query large binary structures like JSON without loading everything
- Scoping discipline in the agent prompt (not a repo, but the highest-leverage fix)

## Pattern 4: Bidirectional and reply-back paths

**What REA misses:** Communication that flows back from main to renderer. The SystemDesign Academy run found 18 outbound channels but none of the 8 reply-back sends. The DevToolLab run paired 1 of 207 renderer transmissions with its handler.

**Why:** REA's IPC tracing follows the declared channel names in one direction. Reply handlers registered dynamically or through wrapper functions are not connected.

**Repos that close it:**
- **mitmproxy** — capture the actual runtime traffic in both directions on an owned/sandboxed target
- **mitmproxy2swagger** — turn captured bidirectional traffic into an OpenAPI spec
- **playwright** — drive the UI and observe the full round trip

## Pattern 5: Obfuscated and minified client code

**What REA misses:** Minified variable names, encoded strings, and control-flow flattening. DX-Ball worked because it was unobfuscated; 22 of 55 functions still did not reach byte-identical. Real production bundles are worse.

**Why:** Static analysis of obfuscated code produces pseudocode that is structurally correct but semantically opaque.

**Repos that close it:**
- **webcrack** — deobfuscates and unminifies bundles
- **restringer** — reconstructs encoded strings
- **humanify** — uses an LLM to rename minified variables through the AST without breaking code
- **wakaru** — decompiles modern frontend bundles

## Pattern 6: Native add-on and binary internals

**What REA misses:** The Hyper run found 6 native add-ons but their internals stayed opaque unless Ghidra/Hopper/IDA were present and configured. angr, Triton, and Qiling were not in the default path.

**Why:** REA routes to external engines but does not automatically escalate to symbolic or emulation analysis when static decompilation stalls.

**Repos that close it:**
- **angr** — symbolic execution for difficult algorithms
- **Triton** — dynamic symbolic analysis
- **Qiling** — cross-platform binary emulation
- **Unicorn** — processor emulation for isolated functions

## Pattern 7: Server-side and encrypted logic

**What REA misses:** Anything not in the client artifact. API business logic, encrypted payloads, DRM, and remote configuration are structurally invisible.

**Why:** No client-side tool can observe a server. This is not a tooling gap; it is a category boundary.

**Repos that close it (approximate, not recover):**
- **mitmproxy** — capture the request/response shapes on owned targets
- **blackboxprotobuf / pbtk** — infer protobuf schemas from captured samples
- **ollama** (local) — approximate opaque AI behavior with an owned model
- **hypothesis / Z3** — model the observable input/output behavior as constraints

## Pattern 8: Security and configuration state

**What REA misses:** The NateCue run reported 0 nodeIntegration files when the source had 4, because the setting was built dynamically. Fuse states on non-macOS/Windows were reported as unknown.

**Why:** Security-relevant configuration is often the least literal, most computed part of an app.

**Repos that close it:**
- **playwright** — read the actual runtime browser state
- **bubblewrap / nsjail / Firecracker** — isolate and inspect untrusted artifacts safely
- REA's own fuse inspector (already present; the gap is cross-platform coverage)

## The cross-cutting pattern

Across all eight patterns, the same sentence appears in REA's own output: **"Missing coverage is unknown, not absence."** REA is honest about what it did not see. It is not built to go get what it did not see. That retrieval step — the escalation from "unknown" to "observed by another method" — is the layer your repo adds.

The gauntlet loop and product-understanding layer handle the semantic side (what the app is, who uses it, what should exist). This document handles the mechanical side (which free local tool closes which category of blind spot).

## Priority for adapter work

Tier 1 (closes the most common patterns): webcrack, restringer, wakaru, mitmproxy, playwright
Tier 2 (closes native and runtime gaps): angr, Triton, Qiling, rr, PANDA
Tier 3 (closes protocol and approximation gaps): blackboxprotobuf, pbtk, mitmproxy2swagger, ollama, hypothesis

All are free, local-runtime, and pinable. None require paid APIs.
