# Acceptance and evidence coverage

| Test | Pass condition | Status |
|---|---|---|
| Public entry | Both pages load, feature anchor resolves, Flatpack webinar target resolves and FAQ toggles by click and keyboard | Passed on target. E01/E02 |
| F03 isolation | Client A sees only A after direct lookup/export/stream/worker replay across A and B. Scoped roles and test/live separation hold. | DB subcase tested on owned fixture. End-to-end pending |
| F04 pipeline | Two users edit one deal, stale move returns a conflict, lost reason persists, audit shows one accepted move | Pending |
| F05–06 capture | Repeated delivery yields one submission and durable event, transaction failure yields neither, delayed action respects consent and pause, retries retain audit | DB subcase tested on owned fixture. Scheduler, browser, consent and network pending |
| F07 channels | Duplicate inbound receipt yields one message, redelivery and ambiguous outbound timeout reconcile, human takeover blocks the next AI action | Pending in owned provider sandboxes |
| F08 booking/payment | Two requests compete for same slot, at most one wins, replayed payment callback creates one transition, DST and cancel/refund cases reconcile | Pending |
| F09–10 publish | Publish version, validate embed and revert. Schedule one sandbox post and record provider result. | Pending |
| F11 migrate | Dry run diff matches the committed outcome, retry and rollback preserve source references, backup restores to a clean instance | Pending |
| F12 contract | Exercise permitted resources and error modes with sandbox keys. Delayed webhook retries preserve event identity and tally circuit state. | Documentation only |
| F13 optional | Owner selects and scopes state models and demo accounts before implementation | Pending |

Synthetic fixtures demonstrate the named mechanisms. Functional equivalence requires an authorized target workspace and a prospective held-out matrix, with the same inputs, failure conditions, outcomes and tolerances. Use the published API profile where it applies. Compare completion state and side effects before comparing speed. Capture median and worst observed durations with sample size and environment. Browser sample covers single runs at desktop and Flatpack mobile width, with no latency or accessibility conformance claim.
