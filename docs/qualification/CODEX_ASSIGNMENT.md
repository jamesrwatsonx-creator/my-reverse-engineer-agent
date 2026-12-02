# Independent Codex assignment: reproduce the Claude live qualification

Claude qualified the Jev decision layer and the Claude CLI worker on 2026-12-02 ([jev-claude-live.json](jev-claude-live.json)). You are the separate reviewer. Reproduce or refute those results from this branch and qualify the Codex worker the same way. Do not trust the Claude receipt: re-derive every claim you sign.

## Rules
- Start from the commit that adds this file on `architecture/concurrent-gauntlet-runtime`. Read AGENTS.md first.
- Use `.runtime-venv` (`python scripts/runtime_setup.py setup` if absent). No other installs, no global upgrades, no new discovery sources, no paid Treg endpoints, no architecture changes.
- `TYPESAFE_API_KEY` comes from the process environment only. Never print, log or commit it.
- Bound usage: at most 2 live Codex investigation runs and about 40 Jev requests.
- Fix only defects your tests expose. Each fix gets a regression test that fails on the old code.

## Tasks
1. **Baseline.** Run `python -m unittest discover -s tests -v` and `python scripts/gap_engine.py audit --slug runtime-smoke`. Expect 75 tests (2 skipped) and a valid audit.
2. **Review the Claude fixes.** Read the diff from `a28e7c9`. For each of the 8 defects in the receipt, judge whether the fix addresses the root cause, whether its test would catch a regression, and whether it weakens a gate. In particular, check that `--json-schema` output still passes `validate_response` and that worker-error text can never carry model or target text.
3. **Jev reproduction.** Run `fixtures/qualification/discovery/jev_mode_comparison.py` on both receipt requirements. Confirm shadow equals off, advisory changes relevance only, and no gate or cost decision changes. Report your own quality judgement of the changed scores; do not reuse Claude's.
4. **Codex worker live run.** Use the receipt's pipeline command with `"worker_provider": "codex"` and the same bounds. Record per-task status, failure detail, duration, findings, evidence citations, discovery runs and Jev metrics. The Codex path has no `--json-schema` equivalent wired. If free-text JSON fails, consider `codex exec --output-schema` from official Codex docs, and verify it before you rely on it.
5. **Open limitations.** Assess whether to fix, and with what smallest change, without expanding the architecture:
   - lexical facet coverage ends in `build` when Jev rates a lead relevant;
   - `jev_max_calls` 12 is exhausted early;
   - long GitHub phrases return EMPTY.
6. **Receipt.** Write `docs/qualification/codex-review.json` with reviewer, commit, commands, results, agreements and disagreements with the Claude receipt, and residual risks. Update `RUNTIME_STATUS.md` for the Codex worker only from your own evidence.
7. Commit, push and confirm both CI jobs (Linux and Windows) pass.

## Do not
- Promote any catalog entry or claim functional equivalence.
- Commit `investigations/claude-live-*` or any live run folder. They are local evidence; their state hashes are in the receipt.
