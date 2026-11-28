"""Deterministic checkers (ground truth). No model involved."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata

NUM = re.compile(r"-?\d[\d,]*(?:\.\d+)?")


# ------------------------------------------------------------------ math (GSM8K)
def gold_math(answer_field: str) -> str:
    return answer_field.split("####")[-1].strip().replace(",", "")


def extract_math(text: str) -> str | None:
    m = re.search(r"####\s*(-?[\d,]*\.?\d+)", text) or re.search(r"(?i)final answer\s*[:=]?\s*\$?\s*(-?[\d,]*\.?\d+)", text) \
        or re.search(r"\\boxed\{\s*\$?(-?[\d,]*\.?\d+)", text)
    if m:
        return m.group(1).replace(",", "")
    nums = NUM.findall(text)
    return nums[-1].replace(",", "") if nums else None


def check_math(text: str, gold: str) -> tuple[float, str | None]:
    got = extract_math(text)
    if got is None:
        return 0.0, None
    try:
        return float(abs(float(got) - float(gold)) < 1e-6), got
    except ValueError:
        return 0.0, got


# ------------------------------------------------------------------ code (MBPP)
def extract_code(text: str) -> str:
    blocks = re.findall(r"```(?:python|py)?\s*\n(.*?)```", text, re.S)
    return max(blocks, key=len) if blocks else text


def _sandboxed(cmd: list[str], workdir: str) -> list[str]:
    """On macOS, run under sandbox-exec: no network, and no file writes outside the temp working dir."""
    if sys.platform != "darwin" or not shutil.which("sandbox-exec"):
        return cmd
    d = os.path.realpath(workdir)
    profile = ("(version 1)(allow default)(deny network*)(deny file-write*)"
               f'(allow file-write* (subpath "{d}") (literal "/dev/null") (literal "/dev/dtracehelper"))')
    return ["sandbox-exec", "-p", profile, *cmd]


def check_code(text: str, tests: list[str], imports: list[str] | None = None, timeout: float = 10.0) -> tuple[float, str]:
    """Run hidden tests in a subprocess with a timeout, an empty environment and a temp working dir.
    For untrusted models prefer `sandbox="docker"` in the Inspect task (see tasks/families.py)."""
    code = "\n".join(imports or []) + "\n" + extract_code(text) + "\n\n" + "\n".join(tests) + "\nprint('__ALL_PASSED__')\n"
    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, "solution.py")
        with open(f, "w") as fh:
            fh.write(code)
        try:
            r = subprocess.run(_sandboxed([sys.executable, "-I", f], d), capture_output=True, text=True, timeout=timeout,
                               cwd=d, env={"PATH": "/usr/bin:/bin"})
        except subprocess.TimeoutExpired:
            return 0.0, "timeout"
    ok = r.returncode == 0 and "__ALL_PASSED__" in r.stdout
    return float(ok), "pass" if ok else (r.stderr.strip().splitlines() or ["fail"])[-1][:200]


# ------------------------------------------------------------------ factual (SimpleQA)
def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(a|an|the)\b", " ", s)
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", s).split())


ABSTAIN = re.compile(r"(?i)\b(i don'?t know|not sure|cannot determine|unable to (find|determine)|no reliable information)\b")


def check_factual(text: str, gold: str) -> tuple[float, str]:
    """1 if the gold answer (normalised) appears in the first 300 chars of the answer; abstentions score 0 and are flagged."""
    if ABSTAIN.search(text[:300]):
        return 0.0, "abstain"
    head = _norm(text[:300])
    g = _norm(gold)
    if g and (f" {g} " in f" {head} "):
        return 1.0, "match"
    gn = NUM.findall(gold)
    if gn and len(g.split()) <= 3 and all(x.replace(",", "") in head.replace(",", "") for x in gn):
        return 1.0, "number match"
    return 0.0, "no match"


# ------------------------------------------------------------------ mcq (MMLU-Pro)
def extract_choice(text: str, n_options: int) -> str | None:
    letters = "ABCDEFGHIJ"[:n_options]
    m = re.search(rf"(?i)answer\s*(?:is|:)?\s*\(?([{letters}])\)?\b", text)
    if m:
        return m.group(1).upper()
    m = re.findall(rf"\(([{letters}])\)|\b([{letters}])\)", text)
    if m:
        return (m[-1][0] or m[-1][1]).upper()
    m = re.match(rf"\s*\(?([{letters}])\)?[\s.:]", text + " ")
    return m.group(1) if m else None


def check_mcq(text: str, gold_letter: str, n_options: int) -> tuple[float, str | None]:
    got = extract_choice(text, n_options)
    return float(got == gold_letter), got


# ------------------------------------------------------------------ IFEval (subset of instruction types)
def _words(t: str) -> int:
    return len(re.findall(r"\b\w+\b", t))


def _sentences(t: str) -> int:
    return len([s for s in re.split(r"(?<=[.!?])\s+", t.strip()) if s])


def _rel(value: int, relation: str, n: int) -> bool:
    return value < n if relation == "less than" else value >= n


IFEVAL: dict[str, callable] = {
    "punctuation:no_comma": lambda t, k: "," not in t,
    "change_case:english_lowercase": lambda t, k: t == t.lower(),
    "change_case:english_capital": lambda t, k: t == t.upper(),
    "length_constraints:number_words": lambda t, k: _rel(_words(t), k["relation"], k["num_words"]),
    "length_constraints:number_sentences": lambda t, k: _rel(_sentences(t), k["relation"], k["num_sentences"]),
    "length_constraints:number_paragraphs": lambda t, k: len([p for p in re.split(r"\s*\*\*\*\s*", t.strip()) if p.strip()]) == k["num_paragraphs"],
    "detectable_format:number_bullet_lists": lambda t, k: len(re.findall(r"(?m)^\s*[*-]\s", t)) == k["num_bullets"],
    "detectable_format:title": lambda t, k: bool(re.search(r"<<[^\n]+>>", t)),
    "detectable_format:json_format": lambda t, k: _is_json(t),
    "detectable_format:multiple_sections": lambda t, k: len(re.findall(rf"(?m)^\s*{re.escape(k['section_spliter'])}\s*\d+", t)) >= k["num_sections"],
    "detectable_format:number_highlighted_sections": lambda t, k: len(re.findall(r"\*[^\n*]+\*", t)) >= k["num_highlights"],
    "detectable_content:number_placeholders": lambda t, k: len(re.findall(r"\[[^\]]+\]", t)) >= k["num_placeholders"],
    "detectable_content:postscript": lambda t, k: bool(re.search(rf"(?im)^\s*{re.escape(k['postscript_marker'])}", t)),
    "keywords:existence": lambda t, k: all(re.search(rf"(?i)\b{re.escape(w)}\b", t) for w in k["keywords"]),
    "keywords:forbidden_words": lambda t, k: not any(re.search(rf"(?i)\b{re.escape(w)}\b", t) for w in k["forbidden_words"]),
    "keywords:frequency": lambda t, k: _rel(len(re.findall(rf"(?i)\b{re.escape(k['keyword'])}\b", t)), k["relation"], k["frequency"]),
    "startend:end_checker": lambda t, k: t.strip().endswith(k["end_phrase"].strip()),
    "startend:quotation": lambda t, k: t.strip().startswith('"') and t.strip().endswith('"'),
}


def _is_json(t: str) -> bool:
    s = t.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        json.loads(s)
        return True
    except ValueError:
        return False


def supported_ifeval(ids: list[str]) -> bool:
    return all(i in IFEVAL for i in ids)


def check_ifeval(text: str, ids: list[str], kwargs: list[dict]) -> tuple[float, list[bool]]:
    """Strict: 1 only if every instruction is followed."""
    res = []
    for i, k in zip(ids, kwargs, strict=True):
        k = {a: b for a, b in (k or {}).items() if b is not None}
        try:
            res.append(bool(IFEVAL[i](text, k)))
        except (KeyError, TypeError):
            res.append(False)
    return float(all(res)), res
