# Product Understanding and Adjacent Features

This stage runs in parallel with full REA-style observation. It does not restrict or filter what REA examines. It adds an industry and user-job view so the rebuild can include useful adjacent capabilities that become visible once the product category is clear.

## Purpose

- Recover what the application presents itself as and what industry it sits in.
- Identify the surrounding jobs the user still handles outside the app.
- Automatically surface features that would make a rebuilt version more useful, without requiring a long interview.

## Inputs (lightweight)

- Target name, public URL, or short description.
- Any public docs, marketing pages, or help center links already collected during recon.
- Observed capabilities from the REA/Playwright/mitmproxy pass (when available).

## Process (token-light)

1. Classify the product category and primary user job from the target’s own presentation and any public material.
2. List the major capabilities the app already exposes.
3. Note the common adjacent jobs users in that industry still do by hand or in other tools (database import, branding assets, content from daily activity, website generation from a business name, etc.).
4. Emit a short set of candidate additions that fit the observed product, each with a one-line rationale and a suggested open-source or local component.

No multi-turn questioning of the owner. The classification and adjacent-feature list are generated from the target’s public face and the observation results.

## Output

Write `investigations/<slug>/product_understanding.json`:

```json
{
  "category": "string",
  "primary_job": "string",
  "observed_capabilities": ["..."],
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

## Example adjacent features

- CRM / funnel builder → website generation from business name/URL, branding package, personal business agent, one-click database import.
- Voice / transcription tool → daily workflow reconstruction from transcripts, suggested newsletter or social drafts.
- Any app → easier data import, document-aware agent, packaging that matches how the user actually works.

These are starting points. The concrete list is generated per target.
