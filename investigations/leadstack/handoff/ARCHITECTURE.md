# Proposed architecture

Deploy one modular web application and one worker per agency installation against a PostgreSQL database. Serve marketing, app and public tokenized links from clearly defined routes. Start with server-rendered HTML, interactive board and form editors, OIDC identity and SSE or polling for board refresh. Use PostgreSQL for authoritative state, transactions and durable work. Add object storage when uploads or published sites need it. Leadstack's public maintenance docs cite Firestore and its product docs center the contact and sub-account. PostgreSQL is an independent design choice. [Target architecture](https://www.leadstack.dev/docs/architecture) · [Vendor maintenance](https://www.leadstack.dev/docs/updating)

| Boundary | Records and constraints |
|---|---|
| Identity and tenancy | Agency, workspace, membership, invitation and branding. Workspace role is checked on every operation. Scope rows by workspace and live/test mode, use composite foreign keys and a restricted application DB role with row policies. |
| CRM | Contact, contact identity, consent, custom value, note, deal, stage, task and timeline activity. Store currency as minor units with currency code. Use optimistic version for deal transitions. Normalize identity and make ambiguous merges operator-visible. |
| Capture | Form, form version, field, submission and attribution. Public IDs resolve to one published form version, workspace and mode. Persist submission, contact and event in one transaction. |
| Automation | Definition, immutable revision, run, step attempt, pause flag, outbox event and delivery. Pin each run to a definition version. Claim jobs with a lease and unique action key. Retry boundedly and reconcile ambiguous provider outcomes before resending. |
| Channels | Connection references a credential in an agency-owned secret store. Conversation, participant, message and delivery status map provider IDs within workspace and channel. Preserve provider/receipt timestamps. |
| Calendar and payments | Calendar, availability rule, hold, booking, quote, invoice and payment attempt. Store zone plus UTC instants. Prevent overlapping reservations transactionally. Confirm paid state from verified provider events. |
| Publishing and migration | Site revision and deployment log support atomic publish and rollback. Import run, mapping and row outcome support dry run, idempotent restart and audit. |

For form ingest, resolve an authorized publication, validate against its version, reserve the idempotency key, then commit the submission, contact, timeline and outbox together. In test mode suppress live sends. Before each action check workspace pause, consent, connection and previous delivery outcome. Log attempted, skipped, accepted and failed separately. Treat provider acceptance and customer delivery as distinct. Operator access derives from membership. Public booking, form and invoice operations use purpose-bound opaque identifiers with expiry where applicable.

Use server-side checks before database access, database row policies as a second boundary, and workspace-qualified jobs, file keys and streams. Trace requests with correlation IDs and avoid putting customer message bodies in infrastructure logs. Keep an export/import format and run a restore drill before launch. Verify production concurrency and isolation on the deployed PostgreSQL release.
