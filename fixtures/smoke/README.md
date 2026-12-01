# Smoke Fixtures

Minimal owned inputs that prove an adapter can be invoked and produce a receipt.

These fixtures do not claim to reverse-engineer any real target. They exist only to move a tool from NOT_RUN to SMOKE_PASSED after a successful adapter run.

## Current fixtures

- `kaitai/example.ksy` — tiny Kaitai grammar
- `fastcheck/example.js` — placeholder property test

Add more under this directory as adapters are implemented. Never place secrets or target-derived proprietary data here.
