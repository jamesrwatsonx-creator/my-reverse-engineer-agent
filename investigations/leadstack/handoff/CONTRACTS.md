# Interface requirements

E04 is the source of the target's published integration contract. Reconfirm it before claiming compatibility. The public documentation page had HTTP 200. No credentialed API requests were exercised. [API reference](https://www.leadstack.dev/docs/api)

| Topic | Compatibility profile from E04 |
|---|---|
| Resources | Contacts, deals, tasks and calendar events have list, create, read, patch and delete paths under v1. There is a separate form-submission write path and a workspace-conditional Field Services surface. |
| Authorization | Bearer keys scoped to one workspace and one mode. Admin supports CRUD. The forms-ingest scope is restricted to form submission and that route permits browser CORS. |
| Version | Date version 2026-06-15, explicit LeadStack-Version header or key default. |
| Write replay | POST, PATCH and DELETE support Idempotency-Key and a 24-hour replay window. Reuse with different body returns 409. Preserve digest and result with a unique workspace, mode, credential and key scope for the new build. |
| Errors and listing | Structured error code and request ID. Cursor pagination for contacts with default 20 and max 100. Documented per-key rate limits and Retry-After. |
| Form submission | Values by published field ID. Create contact and activity, emit event and run the configured workflow. Test mode skips live follow-up. |
| Events | Sign timestamp and raw bytes with HMAC-SHA256. Key rotation, constant-time verification and replay handling are required for a new build. Docs describe three retries at 1, 5 and 30 minutes and auto-pause after ten consecutive failures. |
| CRM transitions | Deal stages include new, contacted, qualified, proposal, won and lost. Task completion timestamps the transition. Calendar states include scheduled, awaiting payment, completed, canceled and no-show. |

Define schemas in OpenAPI, use semantic events internally, and version the external serialization. Define cursor ordering, replay during an in-progress write, PII retention and webhook retry accounting as explicit implementation decisions. For an initial release, expose a test namespace with fake providers. Gate real channel activation on delivery and reconciliation receipts.
