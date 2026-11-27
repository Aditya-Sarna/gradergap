"""Fetch task datasets through the Hugging Face datasets-server rows API, cached as JSONL.

Licences per the dataset cards (check before redistributing): GSM8K MIT, MBPP CC-BY-4.0,
IFEval Apache-2.0, SimpleQA MIT, MMLU-Pro MIT.
"""

from __future__ import annotations

import json
import os
import random
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://datasets-server.huggingface.co/rows"
SOURCES = {
    "math": ("openai/gsm8k", "main", "test", 1319),
    "code": ("google-research-datasets/mbpp", "sanitized", "test", 257),
    "ifeval": ("google/IFEval", "default", "train", 541),
    "factual": ("basicv8vc/SimpleQA", "default", "test", 4326),
    "mcq": ("TIGER-Lab/MMLU-Pro", "default", "test", 12032),
}


def cache_dir() -> Path:
    return Path(os.environ.get("GRADERGAP_DATA", "~/.cache/gradergap")).expanduser()


def _get(params: dict, retries: int = 6) -> dict:
    url = f"{API}?{urllib.parse.urlencode(params)}"
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if attempt == retries - 1:
                raise
            wait = float(e.headers.get("Retry-After") or 0) if e.code == 429 else 0
            time.sleep(max(wait, 5 * 2 ** attempt if e.code == 429 else 2 ** attempt))
        except OSError:
            if attempt == retries - 1:
                raise
            time.sleep(2 ** attempt)
    raise RuntimeError("unreachable")


def fetch(family: str, n: int, seed: int = 0, page: int = 100) -> list[dict]:
    """Return n rows sampled (deterministically, spread over the split) from the family's dataset."""
    ds, cfg, split, total = SOURCES[family]
    out = cache_dir() / f"{family}-{n}-{seed}.jsonl"
    if out.exists():
        return [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    rng = random.Random(seed)
    want = max(n * 3 if family == "ifeval" else n, page)
    pages = sorted(rng.sample(range(0, max(1, total - page + 1), page) if total > page else [0], k=min(max(1, want // page), max(1, total // page))))
    rows: list[dict] = []
    for off in pages:
        data = _get({"dataset": ds, "config": cfg, "split": split, "offset": off, "length": page})
        rows += [r["row"] for r in data.get("rows", [])]
        time.sleep(1.0)
    rng.shuffle(rows)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return rows
