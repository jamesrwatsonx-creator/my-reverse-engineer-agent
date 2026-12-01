# Product Understanding and Adjacent Features

This stage runs in parallel with full REA-style observation. It does not restrict or filter what REA examines. It adds an industry, workflow, and related-app view so the rebuild can include useful capabilities that become visible once the product’s place among other tools is clear.

## Purpose

- Recover what the application presents itself as and what industry or workflow it sits in.
- Identify the surrounding jobs the user still handles outside the app, and the other applications that commonly appear in the same workflow.
- Automatically surface features that would make a rebuilt version more useful, without requiring a long interview.

Apps tend to group. A CRM is rarely used alone; it sits next to a website builder, an email tool, a calendar, a form tool, and a document store. A voice transcription tool sits next to a notes app, a newsletter draft, and a task list. Recognizing those groupings reveals both missing pieces in the original and natural additions for the rebuild.

## Inputs (lightweight)

- Target name, public URL, or short description.
- Any public docs, marketing pages, or help center links already collected during recon.
- Observed capabilities from the REA/Playwright/mitmproxy pass (when available).

## Process (token-light)

1. Classify the product category and primary user job from the target’s own presentation and any public material.
2. List the major capabilities the app already exposes.
3. Note the other applications or manual steps that commonly appear in the same user workflow (the grouping).
4. Emit a short set of candidate additions that fit the observed product and its grouping, each with a one-line rationale and a suggested open-source or local component.

No multi-turn questioning of the owner. The classification, grouping, and adjacent-feature list are generated from the target’s public face and the observation results.

## Output

Write `investigations/<slug>/product_understanding.json`:

```json
{
  "category": "string",
  "primary_job": "string",
  "observed_capabilities": ["..."],
  "related_apps_and_jobs": ["apps or manual steps that commonly sit next to this one"],
  "adjacent_opportunities": [
    {
      "feature": "string",
      "rationale": "string",
      "suggested_components": ["..."]
    }
  ],
  "sources": ["public-url-or-observation-id"]
}
```

This file is advisory. It does not block the REA observation path and does not change knowledge_status labels.

## Integration

- The orchestrator includes the product-understanding file in the rebuild kit when it exists.
- Gap routes remain unchanged; adjacent features are additive recommendations, not replacements for evidence-backed gaps.
- REA, Playwright, mitmproxy, and the other wired tools continue to run on the full target.

## Example groupings and additions

- CRM / funnel builder sits next to website builders, email tools, calendars, form tools, and document stores → website generation from business name/URL, branding package, personal business agent, one-click database import.
- Voice / transcription tool sits next to notes, task lists, and content drafts → daily workflow reconstruction from transcripts, suggested newsletter or social drafts.
- Any app → easier data import, document-aware agent, packaging that matches how the user actually works.

These are starting points. The concrete list is generated per target.
