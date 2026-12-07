#!/usr/bin/env python3
"""Regenerates CLAUDE.md's per-sound section from the recipes.

The tuning notes live in each recipe's `TUNING` string, next to the parameters
they describe. That is the point: documentation kept in a separate file drifts
away from the preset it documents, and a tuning guide that describes a sound you
no longer have is worse than none. Only the region between the generated markers
is rewritten; everything else in CLAUDE.md is hand-written and preserved.
"""

from pathlib import Path

from vitalkit import project

PROJECT = project.find_project()
CLAUDE_MD = project.claude_md(PROJECT)

START = "<!-- generated:start -->"
END = "<!-- generated:end -->"


def render_sounds(modules) -> str:
    blocks = [
        START,
        "<!-- Regenerate with `python3 build.py --docs`. Edit the recipes' TUNING",
        "     strings, not this region. -->",
        "",
    ]
    for module in modules:
        blocks += [
            f"### {module.NAME}",
            "",
            f"*{module.STYLE}* — {module.COMMENT}",
            "",
            f"**Macros:** {' · '.join(module.MACROS)}",
            "",
            module.TUNING.strip(),
            "",
        ]
    blocks.append(END)
    return "\n".join(blocks)


def generate_docs(modules) -> str:
    text = CLAUDE_MD.read_text()
    if START not in text or END not in text:
        raise ValueError(f"{CLAUDE_MD.name} is missing its generated markers")

    head, _, rest = text.partition(START)
    _, _, tail = rest.partition(END)
    updated = head + render_sounds(modules) + tail
    CLAUDE_MD.write_text(updated)
    return updated
