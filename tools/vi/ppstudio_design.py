#!/usr/bin/env python3
"""Headless PPStudio design profiles; reuse the bundled visual/style references.

This module owns design guidance, not rendering or provider routing. The caller
selects a profile by communication intent (or explicit user preference), and
uses its contract as authoring context. No user text is interpreted as a path.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from ppstudio_illustrations import catalog as illustration_catalog

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "ppt-master"
SCHEMA = "ppstudio.design-profile.v1"
DEFAULT = "modern-soft"

# Original PPStudio tokens; bundled references remain the source of design
# method and layout vocabulary. These are defaults, not brand identities.
PROFILES = {
    "modern-soft": {
        "label": "Modern Soft",
        "intent": "General presentations, service explanations, friendly professional communication",
        "visual": "soft-rounded",
        "method": None,
        "layout": "presentation_core",
        "pages": ["hero_statement", "editorial_split", "process_timeline", "three_card", "data_story"],
        "palette": {"background": "#F8FAF8", "surface": "#E6EFEA", "ink": "#18352F",
                    "muted": "#465E56", "accent": "#236C58", "on_accent": "#FFFFFF"},
        "fonts": {"title": "Calibri", "body": "Calibri"},
        "type_px": {"cover": 72, "title": 52, "body": 38, "label": 32, "source": 24},
        "space_px": {"margin": 72, "gutter": 32, "padding": 28, "radius": 24},
        "composition": "Open asymmetric split, quiet tint planes, purposeful curves; group with whitespace before containers. Alternate hero, flow and evidence.",
    },
    "executive-editorial": {
        "label": "Executive Editorial",
        "intent": "Leadership decisions, policy briefings, administrative and analytical reports",
        "visual": "editorial",
        "method": "consulting-decision",
        "layout": "report_core",
        "pages": ["cover", "two_content", "chart_insight", "table_summary", "process_timeline", "closing"],
        "palette": {"background": "#FAF9F6", "surface": "#EFEDE6", "ink": "#17283A",
                    "muted": "#465365", "accent": "#315C83", "on_accent": "#FFFFFF"},
        "fonts": {"title": "Georgia", "body": "Arial"},
        "type_px": {"cover": 68, "title": 48, "body": 38, "label": 32, "source": 24},
        "space_px": {"margin": 64, "gutter": 40, "padding": 24, "radius": 4},
        "composition": "Assertion headline, one primary proof, asymmetric columns and fine rules; use restrained color and direct data labels instead of repeated heavy cards.",
    },
    "learning-story": {
        "label": "Learning & Story",
        "intent": "Teaching, hands-on workshops, instructional and explanatory decks",
        "visual": "soft-rounded",
        "method": "workshop-teaching",
        "layout": "presentation_core",
        "pages": ["hero_statement", "editorial_split", "process_timeline", "comparison", "title_content"],
        "palette": {"background": "#FBF8F4", "surface": "#EDE7F7", "ink": "#302747",
                    "muted": "#5D536F", "accent": "#655299", "on_accent": "#FFFFFF"},
        "fonts": {"title": "Calibri", "body": "Calibri"},
        "type_px": {"cover": 72, "title": 52, "body": 38, "label": 32, "source": 24},
        "space_px": {"margin": 72, "gutter": 32, "padding": 28, "radius": 28},
        "composition": "Warm illustrated concepts, clear progression, worked example and a separate practice moment; use editable paths and restrained color rather than ornamental blocks.",
    },
}

COMMON = (
    "Choose layout by the slide's communication job; reuse the deck-wide type and spacing rhythm, "
    "not one repeated card grid. Use a single dominant focal point and deliberate negative space.",
    "Preserve facts, language, sources, and requested slide count. Do not invent numbers or quotations. "
    "User-approved brand identity takes precedence over default palette and fonts.",
    "Use installed native fonts with Vietnamese coverage. Apply text_measure.py to actual line budgets "
    "where available; author line breaks deliberately. Enlarge or rearrange a container before reducing type.",
    "In the restricted flat SVG authoring path, use only the caller's allowed elements and attributes; "
    "layout keys are composition references, not installed structured PowerPoint layouts. "
    "Do not emit images, gradients, filters, clipping or off-canvas accents unless the caller explicitly supports them.",
    "Prefer low-contrast background surfaces with high-contrast text; reserve filled accent panels for "
    "emphasis. Do not assume rounded shapes alone make a deck modern.",
    "Static SVG/font checks are not proof of visual quality. Review actual exported PPTX, including editable text, "
    "clipping, overlap and original content; keep failure explicit.",
)


def _reference_paths(profile: dict) -> dict[str, str]:
    result = {
        "visual": f"references/visual-styles/{profile['visual']}.md",
        "layout": f"templates/layouts/{profile['layout']}/templates/design_spec.md",
    }
    if profile["method"]:
        result["method"] = f"templates/styles/{profile['method']}/templates/design_spec.md"
    return result


def _section(text: str, heading: str) -> str:
    """Read one exact Markdown section; fail on missing/ambiguous reference."""
    lines = text.splitlines()
    hits = [i for i, line in enumerate(lines) if line == heading]
    if len(hits) != 1:
        raise ValueError(f"Reference section missing or ambiguous: {heading}")
    start = hits[0] + 1
    end = next((i for i in range(start, len(lines)) if lines[i].startswith("## ")), len(lines))
    return "\n".join(lines[start:end]).strip()


def _load_reference(relative: str) -> str:
    path = SKILL / relative
    if not path.is_file():
        raise ValueError(f"Bundled design reference missing: {relative}")
    return path.read_text(encoding="utf-8")


def _layout_page_types(text: str) -> set[str]:
    # The bundled layout specs use this exact frontmatter list.
    parts = text.split("---", 2)
    if len(parts) != 3 or parts[0].strip():
        raise ValueError("Invalid bundled layout frontmatter")
    match = re.search(r"(?m)^page_types:\s*\n((?:  - [a-z0-9_]+\s*\n)+)", parts[1])
    if match is None:
        raise ValueError("Missing bundled layout page types")
    return set(re.findall(r"(?m)^  - ([a-z0-9_]+)\s*$", match.group(1)))


def catalog() -> dict:
    return {
        "schema": SCHEMA,
        "default": DEFAULT,
        "profiles": [
            {"id": key, "label": value["label"], "intent": value["intent"]}
            for key, value in PROFILES.items()
        ],
        "selection": "Choose by communication intent; explicit user preference wins. Do not classify by keyword alone.",
    }


def illustration_guidance() -> dict:
    result = illustration_catalog()
    result["composition"] = (
        "Treat an illustration as a semantic focal point or supporting element. "
        "For a hero image, reserve roughly one third to one half of the slide, "
        "keep a separate text zone, and use organic silhouettes or curved paths "
        "when they match the subject. Do not add a motif to every slide. "
        "For nature or educational editorial pages, consider warm paper, serif "
        "headlines, restrained green tones and a single large organic vector."
    )
    result["integration"] = (
        "Motif ids are local library references, not SVG tags. A trusted caller "
        "may materialize a motif using ppstudio_illustrations.illustration with "
        "a reserved module and approved palette; otherwise author supported "
        "native paths directly. Never invent an external asset or relax the "
        "caller's sanitizer."
    )
    return result


def contract(profile_id: str = DEFAULT) -> dict:
    if profile_id not in PROFILES:
        raise ValueError(f"Unknown design profile: {profile_id}")
    # JSON round trip avoids shared mutable state across jobs.
    result = json.loads(json.dumps(PROFILES[profile_id]))
    refs = _reference_paths(result)
    visual = _load_reference(refs["visual"])
    layout = _load_reference(refs["layout"])
    if not set(result["pages"]).issubset(_layout_page_types(layout)):
        raise ValueError("Profile refers to unknown bundled layout page types")
    guidance = [
        _section(visual, "## 1. Shape & decoration"),
        _section(visual, "## 2. Typography character"),
        _section(visual, "## 3. Using the deck's colors"),
    ]
    if "method" in refs:
        guidance.append(_section(_load_reference(refs["method"]), "## II. Communication Method"))
    result.update(schema=SCHEMA, id=profile_id, canvas=[1280, 720],
                  references=refs, reference_guidance=guidance,
                  authoring_rules=list(COMMON),
                  mode="flat-svg-guidance", visual_acceptance=False,
                  illustration=illustration_guidance())
    return result


def authoring_context(profile_id: str = DEFAULT) -> str:
    """Return a bounded trusted context; caller retains its SVG safety contract."""
    payload = json.dumps(contract(profile_id), ensure_ascii=False, sort_keys=True)
    if len(payload.encode("utf-8")) > 14000:
        raise ValueError("Design context exceeds bounded budget")
    return ("PPStudio design guidance (subject to the caller's existing format, "
            "safety and native editability constraints):\n" + payload)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--profile", choices=tuple(PROFILES), default=DEFAULT)
    parser.add_argument("--authoring-context", action="store_true")
    args = parser.parse_args(argv)
    if args.list and args.authoring_context:
        parser.error("--list and --authoring-context are mutually exclusive")
    try:
        output = (authoring_context(args.profile) if args.authoring_context else
                  json.dumps(catalog() if args.list else contract(args.profile),
                             ensure_ascii=False, indent=2))
    except (ValueError, OSError) as exc:
        parser.exit(2, f"{exc}\n")
    if hasattr(__import__("sys").stdout, "reconfigure"):
        __import__("sys").stdout.reconfigure(encoding="utf-8")
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
