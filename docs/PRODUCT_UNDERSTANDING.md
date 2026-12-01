# Product Understanding and Adjacent Features

Full REA-style observation runs unrestricted. In parallel, a gauntlet-style pass treats the application as if someone who works on it and troubleshoots it is communicating back: recovering purpose, main users, and how existing capabilities could be done more effectively. Related apps and jobs are derived after both passes have produced findings, not before.

## Dual track

1. **REA track**  
   Runs exactly as official REA does. No filter. Produces evidence, capabilities, and residual gaps.

2. **Gauntlet track**  
   Runs at the same time. Looks at the product category, the public presentation, and the emerging observation results. Asks what the app is for, who uses it, and what surrounding jobs exist. Surfaces places where an existing capability could be more efficient or where an adjacent capability is missing.

The two tracks accumulate information. Where REA is silent or incomplete, the gauntlet track supplies the industry and user-job context that fills the approximation. Related apps and jobs are recorded only after both tracks have run, so the grouping is based on what the app actually revealed rather than on an early guess.

## Purpose

- Recover what the application presents itself as and what industry or workflow it sits in.
- Identify main user types from the target’s presentation and from the kinds of repositories and components that appear.
- After REA and the gauntlet pass, list the other applications or manual steps that commonly sit next to this one.
- Emit two kinds of suggestions:
  - New features that fit the observed product and its grouping.
  - More effective ways to do something the app already does.

## Inputs (lightweight)

- Target name, public URL, or short description.
- Public docs, marketing, or help links collected during recon.
- Capabilities and residuals from the REA pass (when available).

## Process

1. Start REA observation with no restrictions.
2. In parallel, classify category, primary job, and likely user types from the target’s public face and any early observation.
3. After both tracks have findings, record related apps and jobs.
4. Emit candidate additions and efficiency improvements, each with a one-line rationale and suggested components.

No multi-turn owner interview. Classification and suggestions come from the target’s presentation plus the observation results.

## Output

Write `investigations/<slug>/product_understanding.json`:

```json
{
  "category": "string",
  "primary_job": "string",
  "main_user_types": ["..."],
  "observed_capabilities": ["..."],
  "related_apps_and_jobs": ["apps or manual steps that sit next to this one, recorded after REA and gauntlet findings"],
  "feature_options": [
    {
      "feature": "string",
      "rationale": "string",
      "suggested_components": ["..."]
    }
  ],
  "efficiency_improvements": [
    {
      "existing_capability": "string",
      "improvement": "string",
      "rationale": "string",
      "suggested_components": ["..."]
    }
  ],
  "sources": ["public-url-or-observation-id"]
}
```

This file is advisory. It does not block or alter the REA path and does not change knowledge_status labels.

## Integration

- Orchestrator includes the file in the rebuild kit when present.
- Gap routes stay unchanged. Suggestions are additive.
- REA and the other wired tools continue on the full target.

## Examples

- CRM / funnel builder → after observation, related apps include website builders, email, calendars, forms. Feature options: website from business name, branding kit, personal agent, easy import. Efficiency: simpler database import for an existing contacts capability.
- Voice / transcription tool → related: notes, task lists, content drafts. Feature options: daily workflow reconstruction, suggested newsletter drafts. Efficiency: faster local model update from the day’s transcripts.
