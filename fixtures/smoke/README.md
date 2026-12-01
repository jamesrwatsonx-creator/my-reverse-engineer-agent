# Owned smoke fixtures

These inputs exercise tools against known outcomes on this repository's data. Receipt-producing setup and invocation are in the [adapter contract](../../docs/ADAPTER_CONTRACT.md). The [runtime status](../../docs/RUNTIME_STATUS.md) links retained evidence.

| Fixture | Expected outcome | Cloud verification environment |
|---|---|---|
| `fastcheck/example.js` | An incorrect doubling rule shrinks to input 2. The corrected rule passes 20 deterministic runs. | Runnable with installed Node 24 and the pinned fast-check packages. |
| `kaitai/example.ksy`, `sample.bin` | Compile a JavaScript parser, decode version 7, and reject invalid magic. | Runnable with installed Node 24 and pinned compiler/runtime packages. |
| `z3/sat.smt2`, `unsat.smt2` | Return `sat` and `unsat`, respectively. | Runnable in the verification Python environment with `z3-solver`. |
| `pm4py/events.csv` | Discover two Start-to-Finish traces and the expected start and end counts. | Runnable in the verification Python environment with `pm4py`. |
| `daikon/Identity.java` | Chicory traces a varied integer identity method. Daikon should report that method input equals return. | Skipped. Java 21 is present. A JDK with `javac` and a reviewed Daikon distribution are required. |
| `http/server.py`, `k6.js`, `locustfile.py` | GET the loopback health path and receive 200 and `ok`. | Server uses Python stdlib. k6 and Locust require reviewed installations. |
| `openrewrite/` | Dry-run the formatting recipe and produce a patch for the Java sample. | Requires a JDK and Maven to resolve the pinned OpenRewrite plugin and run the recipe. |
| `tlaplus/Counter.tla`, `Counter.cfg` | TLC checks `TypeOK` over the three reachable counter states. | Java 21 is present. A reviewed `tla2tools.jar` is required. |

## Setup notes for fixtures awaiting adapters

- Daikon needs debug symbols from `javac -g Identity.java`. In a disposable fixture copy, use `java -cp "$DAIKONDIR/daikon.jar:." daikon.Chicory --daikon Identity` after license and version review.
- Start the HTTP fixture with `python fixtures/smoke/http/server.py`. Both clients use `http://127.0.0.1:18765/health` with redirects disabled. For k6, use `k6 run fixtures/smoke/http/k6.js` in an environment without HTTP proxy variables. For Locust, use `locust --headless -u 1 -r 1 -t 3s -f fixtures/smoke/http/locustfile.py`. Keep the client and server on the same host.
- In a disposable OpenRewrite fixture copy, `mvn rewrite:dryRun` should write `target/rewrite/rewrite.patch`.
- In a disposable TLA+ fixture copy, use `java -cp "$TLA_TOOLS_JAR" tlc2.TLC -config Counter.cfg Counter.tla`.

The setup notes describe the commands for future adapter work. A tool needs a validated receipt and promotion review before it becomes available to the orchestrator.
