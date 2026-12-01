# Adapter Contract

Adapters turn catalog candidates into receipt-producing tools. They are the only path that can produce a functional_status of PASS.

## Rules

- An adapter must never mutate the investigation target. It only reads permitted fixtures or authorized inputs and writes receipts + artifacts under a controlled output directory.
- If the tool binary/runtime is missing, the adapter must still write a receipt with exit_code != 0 and evidence_label BLOCKED, then exit non-zero.
- Every receipt must validate against `registry/receipt_schema.json`.
- Adapters must record tool_version (or "unknown") and a sanitized host_fingerprint.
- License remains PENDING until an explicit review; adapters must not promote tools themselves. Promotion is performed only by `scripts/promote_tool.py` after receipt review.
- provider_execution_allowed stays false inside the pure planner (`gap_engine.py`). Execution happens only through these adapters.

## Minimal interface

```bash
python adapters/<tool>_adapter.py --fixture fixtures/smoke/<tool>/... --gap-id gap-N --output-dir investigations/<slug>/receipts/
```

Exit 0 only when a valid receipt was written and the tool itself succeeded.

## Promotion

A tool moves from `runtime_status: NOT_RUN` to `SMOKE_PASSED` only after:
1. A receipt exists that validates against the schema.
2. `scripts/promote_tool.py` is run with an explicit review flag.
3. The corresponding entry in `registry/tools.json` is updated.

No global defaults change without a separate review commit.
