# Leadstack independent reconstruction

Leadstack sells agencies a deployable, rebrandable CRM for managing multiple client workspaces. The buyer controls the installation, provider accounts, branding and customer relationship. Agency administrators configure workspaces and invite client staff. Client staff capture and qualify leads, move deals, follow up, book appointments and send quotes. Prospects use public forms, chat, scheduling and payment links. Integration operators migrate data and inspect delivery failures. [Home](https://www.leadstack.dev/) · [Flatpack](https://www.leadstack.dev/flatpack)

| ID | Job and essential behavior | Disposition |
|---|---|---|
| F01 | Public home explains ownership, features and pricing and navigates to feature content | Independently verified for home load and Features anchor (E01) |
| F02 | Flatpack explains self-hosting and migration, links to webinar and pricing, exposes accessible FAQs | Independently verified for disclosures, viewport of 390 px and CTA destinations as recorded in E02. Video behavior remains unverified |
| F03 | Agency provisions and brands a workspace, invites client admins and collaborators, and switches context | Observed but not verified. Vendor describes these roles and isolation (E03) |
| F04 | Maintain contacts, notes, tags and deals. Move deals through a pipeline, capture a lost reason, preserve activity and sync the board | Observed but not verified. Public illustrations and API reference (E03–E04) |
| F05 | Publish an embeddable form, validate fields, capture attribution, create a contact and trigger follow-up | Observed but not verified. Public materials and API reference (E03–E04) |
| F06 | Run delayed workflows, respect consent, pause before the next step, show sent, skipped and failed outcomes | Defensible approximation described in Architecture. Target timing and recovery semantics are unknown (E03) |
| F07 | Triage SMS, email, WhatsApp and Meta conversations. Handle missed calls, review requests and automated qualification or booking | Unresolved with construction brief. Provider delivery, AI handoff and identity mapping require testing (E03) |
| F08 | Publish availability, reminders and paid bookings. Sync Google Calendar. Send branded quotes and invoices with public accept and pay links | Unresolved with construction brief. Provider and booking state transitions remain open (E03–E04) |
| F09 | Generate and publish a marketing site or single-page funnel with a CRM form | Defensible approximation using versioned templates and owned publishing. AI generation and provider behavior remain open (E03) |
| F10 | Schedule Facebook and Instagram posts and expose publish outcomes | Unresolved with construction brief. Public site calls social posting beta (E03) |
| F11 | Import CSV and migrate contacts, tags, fields, opportunities and notes. Make exports portable | Defensible approximation using a mapping preview and reconciliation report. Vendor import and matching semantics are unknown (E02–E03) |
| F12 | Expose workspace-scoped REST resources, activity, signed webhooks and test mode | Observed but not verified. Published API contract available (E04) |
| F13 | Courses, community, SaaS resale and field operations | Unresolved with reason. Public mentions and conditional Field Services API documentation establish scope signals. Availability and workflows remain unconfirmed (E02, E04, E07) |

## Independent journeys

1. Buyer reads the ownership and setup proposition, opens the webinar or pricing and can return to the product overview.
2. Agency owner creates a workspace, applies branding, checks provider readiness, invites a client and runs a synthetic acceptance checklist.
3. Lead loads a published form, enters contact and consent information, submits once and receives a confirmation. The operator sees the contact, attribution and timeline, moves a deal and follows up.
4. Customer requests a slot, completes payment if required, and receives a confirmation. An operator can cancel or reschedule and reconcile calendar and payment state.
5. Migration operator previews mappings and duplicates, imports valid rows and receives an exportable error report.

MVP comprises F01–F06, CSV import and a scoped integration API with one delivery channel. Extend to booking, payments, inbox, richer migration and publishing after the core checks. Full channel coverage, social, courses, resale and field operations require separate acceptance.

## Product opportunities

Operator-owned hosting and integrations are documented product choices. The founder attributes the ownership model to recurring fees and switching friction. A buyer review reports setup friction, while the Flatpack pitch frames setup as assisted assembly. A preflight checklist with resume points could reduce provider setup errors. A workflow dry run and clear delivery timeline could reduce time spent diagnosing missed follow-up. A reversible migration preview could lower switching risk. These are hypotheses. Measure first usable workspace time, time to find a failed step, and import correction rate on owned data. [Flatpack](https://www.leadstack.dev/flatpack) · [Uneed](https://www.uneed.best/tool/leadstack-dev)
