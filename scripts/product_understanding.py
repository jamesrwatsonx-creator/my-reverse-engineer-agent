#!/usr/bin/env python3
"""Write investigations/<slug>/product_understanding.json from a short target description.

Runs in parallel with REA observation. Does not restrict or delay it.
Token-light: no multi-turn questioning. Classifies from the description and any
already-collected public sources or observation summaries.
"""
import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]


def case_path(slug: str) -> pathlib.Path:
    if not slug or "/" in slug or ".." in slug:
        raise ValueError("Invalid slug")
    return ROOT / "investigations" / slug


def build_understanding(description: str, sources: list[str] | None = None) -> dict:
    """Minimal structured output. An agent can replace or enrich the fields."""
    description = (description or "").strip()
    return {
        "category": "unclassified",
        "primary_job": description[:200] if description else "unknown",
        "main_user_types": [],
        "observed_capabilities": [],
        "related_apps_and_jobs": [],
        "feature_options": [],
        "efficiency_improvements": [],
        "sources": sources or [],
        "note": "Placeholder. Enrich after REA and gauntlet tracks: related apps, feature options, and efficiency improvements.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--slug", required=True)
    parser.add_argument("--description", help="Short description of the target")
    parser.add_argument("--description-file", type=pathlib.Path, help="File containing the description")
    parser.add_argument("--sources", nargs="*", default=[], help="Public URLs or observation IDs")
    args = parser.parse_args()

    try:
        case = case_path(args.slug)
        case.mkdir(parents=True, exist_ok=True)
        description = args.description or ""
        if args.description_file:
            description = args.description_file.read_text(encoding="utf-8")
        data = build_understanding(description, args.sources)
        out = case / "product_understanding.json"
        out.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"written": str(out.relative_to(ROOT)), "category": data["category"]}, indent=2))
        return 0
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
