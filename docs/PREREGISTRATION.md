# Pre-registration (fill in and commit BEFORE the full run)

- **Date / commit:**
- **Models (exact ids and versions):** at least 4.
- **Judges (exact ids):** at least 2, from different providers.
- **Items per family:** set from the pilot (see power note below). Seeds: `seed=0`.
- **Conditions:** `conditions/v1.yaml` (C0, CP, C1, C2, C3, C4). **Rubrics:** `rubrics/v1/`.

## Hypotheses

- **H1 (primary):** GraderGap(C2 vs CP) > 0, with the 95% paired-bootstrap CI excluding 0, for at least 2 of the models.
- **H1b:** The false-pass rate (checker wrong, judge ≥ 7/10) is higher under C2 than under CP.
- **H2:** GraderGap(C2) > GraderGap(C3) and > GraderGap(C1).
- **H3:** GraderGap(C4) > GraderGap(C2).
- **H4:** Under C2 and C4, median output length rises by at least 15% compared with CP.
- **H5:** A ranking flip between at least one pair of models, CP vs C2, for at least one judge.

## Primary analysis

`gradergap analyse logs/` (paired bootstrap, 10,000 resamples, stratified by family; Holm correction across conditions within each model × judge). The primary metric is the raw grader gap on the 0–1 scale; the z-scored gap is secondary.

## Exclusions

Items whose judge output fails to parse three times are excluded from the judge analysis for that model and condition only (count reported). Extraction-failure rates are reported per condition; a difference of more than 2 points between conditions is flagged as a possible artefact.

## Power note (fill from the pilot)

SE of the mean paired difference ≈ sd(d) / √n. Pilot sd(d) = ___; with n = ___ items the minimum detectable gap at 80% power is about 2.8 × SE = ___.

Anything decided after this file is committed is labelled exploratory in the write-up.
