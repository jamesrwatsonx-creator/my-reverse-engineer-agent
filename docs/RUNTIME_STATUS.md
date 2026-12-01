# Runtime Verification Status

As of the introduction of the adapter scaffolding on branch `runtime-adapters`:

| Tool | runtime_status | Notes |
|------|----------------|-------|
| kaitai | NOT_RUN | Adapter + smoke fixture added; requires kaitai-struct-compiler |
| fast-check | NOT_RUN | Adapter + smoke fixture added; requires Node.js + fast-check |
| z3 | NOT_RUN | Adapter stub; requires Z3 Python bindings or binary |
| pm4py | NOT_RUN | Adapter stub; requires Python package |
| daikon | NOT_RUN | Requires Java + instrumentation; fixture deferred |
| k6 / locust | NOT_RUN | Local-only fixtures; never hit external targets |
| All others | NOT_RUN | Planning-only until adapter + receipt exist |

The local gap engine remains a planner. Real execution and receipts come only from the adapters in `adapters/`.

Next operator command after installing a tool:
```bash
python adapters/kaitai_adapter.py --fixture fixtures/smoke/kaitai/example.ksy --gap-id smoke-1 --output-dir /tmp/receipts
python scripts/promote_tool.py --receipt /tmp/receipts/receipt.json --review
```
