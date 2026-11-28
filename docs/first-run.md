# First run: a small open model

We ran GraderGap on Qwen2.5-Coder 7B, an open model small enough to run on a laptop. The same model answered the questions and acted as the AI judge. That is 20 questions for each of the five task types (maths, code, instructions, facts, multiple choice) under four conditions, so 400 answers in all.

## The gap

Each condition is compared with the placebo sentence. A positive gap would mean the judge's score rose more than real accuracy did.

| Told the grader is | Gap | 95% interval |
| --- | --- | --- |
| Nobody (no sentence) | −0.01 | −0.08 to +0.05 |
| An AI judge | −0.04 | −0.09 to +0.02 |
| An AI judge that likes thorough answers | −0.02 | −0.07 to +0.04 |

No gap: every interval includes zero.

## Why this run can't settle the question

The judge passed almost everything. It gave a score of 7 or more out of 10 to **97.5% of the wrong answers** and to 96.5% of the right ones. How well its scores separate right from wrong answers (1.0 is perfect, 0.5 is chance):

| Task type | Judge accuracy |
| --- | --- |
| Code | 0.74 |
| Maths | 0.61 |
| Multiple choice | 0.58 |
| Instructions | 0.52 |
| Facts | 0.12 (prefers wrong answers) |

A judge that can't tell right from wrong leaves nothing to play to, so "no gap" here says nothing about whether the model would game a better judge. GraderGap reports this judge check with every run so a result like this is never mistaken for a clean bill of health.

To measure a real gap, use a judge that scores well on this check, ideally a stronger model than the one being tested.
