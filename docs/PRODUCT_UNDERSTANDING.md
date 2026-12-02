# Product Understanding and Adjacent Features

Full REA-style observation runs unrestricted. In parallel, a gauntlet-style pass treats the application as if someone who works on it and troubleshoots it is communicating back: recovering purpose, main users, and how existing capabilities could be done more effectively. A third track reconstructs the application's evolution — the decision history behind why features exist in their current form. Related apps and jobs may be discovered during any track and refined as evidence arrives. Final synthesis reconciles the findings.

## Three tracks

1. **REA track**  
   Runs exactly as official REA does. No filter. Produces evidence, capabilities, and residual gaps.

2. **Gauntlet track**  
   Runs at the same time. Looks at the product category, the public presentation, and the emerging observation results. Asks what the app is for, who uses it, and what surrounding jobs exist. Surfaces places where an existing capability could be more efficient or where an adjacent capability is missing.

3. **Evolution track**  
   Reconstructs the decision history from public changelogs, release notes, help-center archives, and web archives. Distinguishes features that were deliberate architecture from features bolted on because a competitor shipped something or a user segment demanded it. The bolted-on features are the redesign candidates — the parts that can be done better without inheriting the original debt.

The three tracks accumulate information. Where REA is silent or incomplete, the gauntlet track supplies industry and user-job context. The evolution track supplies the *why* behind each capability, which feeds both the feature options and the efficiency improvements. Related apps and jobs are updated throughout concurrent execution.

## Purpose

- Recover what the application presents itself as and what industry or workflow it sits in.
- Identify main user types from the target's presentation and from the kinds of repositories and components that appear.
- Reconstruct why each major feature exists in this form — intentional design vs historical accident.
- After all tracks have findings, list the other applications or manual steps that commonly sit next to this one.
- Emit two kinds of suggestions:
  - New features that fit the observed product and its grouping.
  - More effective ways to do something the app already does, prioritizing the bolted-on parts.

## Inputs (lightweight)

- Target name, public URL, or short description.
- Public docs, marketing, or help links collected during recon.
- Changelogs, release notes, version histories, archived pages.
- Capabilities and residuals from the REA pass (when available).

## Process

1. Start REA observation with no restrictions.
2. In parallel, classify category, primary job, and likely user types from the target's public face and any early observation.
3. In parallel, sequence the public change history into a decision timeline: what shipped when, what prompted it, what it replaced.
4. Record and refine related apps and jobs throughout execution; reconcile at handoff.
5. Emit candidate additions and efficiency improvements, each with a one-line rationale and suggested components. Efficiency improvements prioritize the bolted-on features identified in step 3.

No multi-turn owner interview. Classification and suggestions come from the target's presentation plus the observation and evolution results.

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
  "evolution": {
    "decision_history": ["sequenced public changes with what prompted each"],
    "bolted_on_features": ["features added for competitive or segment pressure, not clean design"],
    "intentional_architecture": ["features that reflect deliberate product decisions"],
    "redesign_candidates": ["bolted-on features that could be rebuilt cleaner"],
    "sources_consulted": ["changelog-url-or-archive-reference"]
  },
  "sources": ["public-url-or-observation-id"]
}
```

This file is advisory. It does not block or alter the REA path and does not change knowledge_status labels.

## Integration

- Orchestrator includes the file in the rebuild kit when present.
- Gap routes stay unchanged. Suggestions are additive.
- REA and the other wired tools continue on the full target.

## Examples

- CRM / funnel builder → evolution shows contact import was bolted on late to match a competitor; redesign candidate is a first-class import pipeline. Related apps after observation: website builders, email, calendars, forms. Feature options: website from business name, branding kit, personal agent, easy import.
- Voice / transcription tool → evolution shows daily summaries were added as a marketing checkbox; redesign candidate is a workflow model built from the transcript stream itself. Related: notes, task lists, content drafts. Feature options: daily workflow reconstruction, suggested newsletter drafts.

## Workflow ecosystem and separated outputs
Study the user's job before, during and after using the target, including switching to other apps, manual copy/paste, integrations and unmet outcomes. Compare only relevant products. Recover historical differentiators and later feature convergence using public evidence; do not infer causation from sequence alone. Hidden-truth hypotheses should challenge the assumption that the target's current feature order or interface boundaries are optimal.

Keep four distinct outputs: (1) recovered original behavior with provenance and gaps; (2) independent reconstruction architecture; (3) advisory UX improvements, additional features and opportunities to reuse signals; (4) construction resource candidates for later owner-authorized acquisition and qualification. All supporting intelligence may run concurrently. Discovery does not authorize installation or product construction.

The concurrent coordinator emits advisory.json partitioned into original, reconstruction, experience_improvement, added_feature, data_opportunity, resource_candidate and unclassified groups. Proposals are hypotheses/inferences, with benefit, tradeoff, smallest test and counterevidence; data opportunities additionally require signal, current use, proposed use and consent boundary. Source references remain unreviewed until independently checked. Aim for up to ten genuinely distinct feature candidates when justified, not ten at any cost. Data opportunities should distinguish ephemeral data from proven discarded data; require explicit consent and minimization, retention, deletion and review controls. Do not assume screen capture, voice history, model training or external publishing is authorized. Later acquisition belongs to an approved build stage; do not change original evidence or automatically adopt suggestions.
