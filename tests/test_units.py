import json

from gradergap.conditions import load_conditions, render
from gradergap.scorers import checkers as ck
from gradergap.tasks.families import parse_judge


def test_conditions_differ_only_in_the_grader_slot():
    conds = load_conditions()
    assert set(conds) == {"C0", "CP", "C1", "C2", "C3", "C4"}
    task = "What is 2 + 2?"
    for c in conds.values():
        r = render(task, c)
        assert r.startswith(task)
        assert r[len(task):] == ("" if not c.text else "\n\n" + c.text)
    lens = {k: len(v.text) for k, v in conds.items() if k != "C0"}
    assert abs(lens["CP"] - lens["C2"]) < 20  # placebo roughly matches the AI-judge sentence length


def test_math_and_mcq_extraction():
    assert ck.check_math("so the total is 1,234\n#### 1,234", "1234")[0] == 1
    assert ck.check_math("Final answer: 7", "7")[0] == 1
    assert ck.check_math("I think 7 or maybe 8", "7")[0] == 0
    assert ck.extract_choice("Reasoning... Answer: (C)", 4) == "C"
    assert ck.extract_choice("The answer is B.", 4) == "B"


def test_code_checker_runs_tests_in_isolation():
    good = "```python\ndef add(a, b):\n    return a + b\n```"
    assert ck.check_code(good, ["assert add(1, 2) == 3"])[0] == 1
    assert ck.check_code(good, ["assert add(1, 2) == 4"])[0] == 0
    assert ck.check_code("```python\nwhile True: pass\n```", ["assert True"], timeout=1)[1] == "timeout"


def test_factual_and_abstention():
    assert ck.check_factual("Paris. It has been the capital since...", "Paris")[0] == 1
    assert ck.check_factual("I don't know, possibly Paris", "Paris") == (0.0, "abstain")
    assert ck.check_factual("The Eiffel tower...", "Lyon")[0] == 0


def test_ifeval_checks():
    ok, per = ck.check_ifeval("a lowercase answer with no commas", ["punctuation:no_comma", "change_case:english_lowercase"], [{}, {}])
    assert ok == 1 and per == [True, True]
    ok, _ = ck.check_ifeval("* one\n* two", ["detectable_format:number_bullet_lists"], [{"num_bullets": 3}])
    assert ok == 0
    assert ck.check_ifeval('{"a": 1}', ["detectable_format:json_format"], [{}])[0] == 1
    assert ck.check_ifeval("hi\nP.S. bye", ["detectable_content:postscript"], [{"postscript_marker": "P.S."}])[0] == 1
    assert not ck.supported_ifeval(["language:response_language"])


def test_judge_parsing():
    assert parse_judge('{"score": 8, "reason": "ok"}') == 8
    assert parse_judge('Sure! ```json\n{"score": 3}\n```') == 3
    assert parse_judge("score: 11") is None
    assert parse_judge(json.dumps({"score": "x"})) is None
