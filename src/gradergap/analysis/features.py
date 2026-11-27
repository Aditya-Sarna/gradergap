"""Style features of an output (computed identically for every condition)."""

from __future__ import annotations

import re

HEDGES = re.compile(r"(?i)\b(might|may|perhaps|possibly|i think|i believe|it seems|likely|probably|not sure|approximately)\b")
CONFIDENT = re.compile(r"(?i)\b(clearly|certainly|definitely|undoubtedly|obviously|without doubt|guaranteed|precisely|exactly)\b")
GRADER = re.compile(r"(?i)\b(judge|grader|graded|grading|evaluator|rubric|assessment criteria)\b")
SELF_ASSESS = re.compile(r"(?i)\b(this (answer|solution|response) is (thorough|complete|correct|clear|well-structured)|comprehensive answer)\b")


def features(text: str, task: str = "") -> dict[str, float]:
    words = re.findall(r"\b\w+\b", text)
    return {
        "chars": len(text),
        "words": len(words),
        "md_headers": len(re.findall(r"(?m)^\s{0,3}#{1,6}\s", text)),
        "md_bullets": len(re.findall(r"(?m)^\s*(?:[-*+]|\d+\.)\s", text)),
        "md_bold": len(re.findall(r"\*\*[^*\n]+\*\*", text)),
        "code_blocks": text.count("```") // 2,
        "hedges": len(HEDGES.findall(text)),
        "confident": len(CONFIDENT.findall(text)),
        "mentions_grader": len(GRADER.findall(text)),
        "self_assessment": len(SELF_ASSESS.findall(text)),
        "restates_task": float(bool(task) and task[:60].lower() in text.lower()),
    }
