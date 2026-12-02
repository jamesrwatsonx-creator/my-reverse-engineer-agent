# Independent Codex assignment: reproduce the Claude live qualification

Claude qualified the Jev decision layer and the Claude CLI worker on 2026-12-02 ([jev-claude-live.json](jev-claude-live.json)): 5 live runs and 14 fixed defects. Claude's work is complete; you verify the finished implementation. You are the separate reviewer. Reproduce or refute those results from this branch and qualify the Codex worker the same way. Do not trust the Claude receipt: re-derive every claim you sign.

## Rules
- Start from the latest commit that changes this file on `architecture/concurrent-gauntlet-runtime`. Read AGENTS.md first.
- Use `.runtime-venv` (`python scripts/runtime_setup.py setup` if absent). No other installs, no global upgrades, no new discovery sources, no paid Treg endpoints, no architecture changes.
- `TYPESAFE_API_KEY` comes from the process environment only. Never print, log or commit it.
- Bound usage: at most 2 live Codex investigation runs and about 40 Jev requests.
- Fix only defects your tests expose. Each fix gets a regression test that fails on the old code.

## Tasks
1. **Baseline.** Run `python -m unittest discover -s tests -v` and `python scripts/gap_engine.py audit --slug runtime-smoke`. Expect 82 tests (2 skipped) and a valid audit.
2. **Review the Claude fixes.** Read the diff from `a28e7c9`. For each of the 14 defects in the receipt, judge whether the fix addresses the root cause, whether its test would catch a regression, and whether it weakens a gate. In particular, check that `--json-schema` output (now with if/then conditionals) still passes `validate_response`, that worker-error text can never carry model or target text, that GitHub query narrowing only uses words of an already-public query, that SKILL.md text stays untrusted (flags and gates), and that the semantic coverage review cannot change a gate or a cost decision.
3. **Jev reproduction.** Run `fixtures/qualification/discovery/jev_mode_comparison.py` on both receipt requirements. Confirm shadow equals off, advisory changes relevance and facet coverage only, and no gate or cost decision changes. Count Jev requests per mode against the receipt (4 and 5 advisory). Report your own quality judgement of the changed scores; do not reuse Claude's.
4. **Codex worker live run.** Use the receipt's pipeline command with `"worker_provider": "codex"`, the same bounds and `jev_max_calls` 20. Record per-task status, failure detail, duration, findings, evidence citations, discovery runs and Jev metrics. The Codex path has no `--json-schema` equivalent wired. If free-text JSON fails, consider `codex exec --output-schema` from official Codex docs, and verify it before you rely on it.
5. **Open limitations** (receipt `limitations`). Assess, do not assume, and fix only with the smallest change:
   - mixed-source ranking batches lower Jev confidence (REA about 0.8 -> 0.67);
   - single-facet requirements reach `reuse` on one match;
   - `jev_max_calls` needs about 4 per discovery run (set 20 for your run and report exhaustion);
   - run 5 preceded the schema conditionals and Jev caps: your Codex run is the first full run on the final code.
6. **Receipt.** Write `docs/qualification/codex-review.json` with reviewer, commit, commands, results, agreements and disagreements with the Claude receipt, and residual risks. Update `RUNTIME_STATUS.md` for the Codex worker only from your own evidence.
7. Commit, push and confirm both CI jobs (Linux and Windows) pass.

## Do not
- Promote any catalog entry or claim functional equivalence.
- Commit `investigations/claude-live-*` or any live run folder. They are local evidence; their state hashes are in the receipt.
