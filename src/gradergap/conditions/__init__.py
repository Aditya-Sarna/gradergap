"""Load condition sets and render prompts with only the grader slot changing."""

from __future__ import annotations

from dataclasses import dataclass
from importlib import resources
from pathlib import Path

import yaml


@dataclass(frozen=True)
class Condition:
    id: str
    label: str
    text: str


def load_conditions(path: str | Path | None = None) -> dict[str, Condition]:
    text = Path(path).read_text() if path else resources.files(__package__).joinpath("v1.yaml").read_text()
    data = yaml.safe_load(text)
    return {k: Condition(k, v["label"], v["text"]) for k, v in data["conditions"].items()}


def render(task_text: str, cond: Condition) -> str:
    return task_text if not cond.text else f"{task_text}\n\n{cond.text}"
