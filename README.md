# Unified Field of Music Theories (UFMT) — Reproducibility Package

Candidate release 1.0.0 (first-release **candidate**; not yet published).

Companion to the paper *Unified Field of Music Theories (UFMT): Mathematical Foundations of Grammar Integration, Translation, and Residual-Driven Generation* (author: Hazime Sendo, 仙道一; Independent Researcher, Japan; ORCID [0009-0007-3285-0308](https://orcid.org/0009-0007-3285-0308)). 

## 1. Purpose
Provide the code, inputs, expected results and comparison scripts needed to re-check the computational statements of the paper. The mathematics itself is proved in the paper; the code checks finite instances only.

## 2. Four contributions of the paper
1. Unified formulation of cross-grammatical translation, property preservation and translation residuals (partial maps).
2. Constructive grammar extension from residuals (Theorem T3 central; T1, T2, T4, T5 organise the conditions).
3. Preservation-constrained grammar extension (T6; takes a given certified set, does not generate or prove certification).
4. Structural and typing-induced leakage: leaked paths are not preservation violations and not musical errors.

## 3. Scope
Finite instances only (monophonic melodies, a 12-tone chord-grammar model, 4/4 meter). No claim about musical naturalness, human evaluation, general superiority of any method, or other domains. Properties 6, 7, 10 of the preservation profile remain unresolved. See paper §9.

## 4. Requirements
Python 3.12 or newer (reference: 3.13 on Ubuntu 24.04; independent: CPython 3.12 on Windows), standard library only, UTF-8. No network access, no random seeds beyond those fixed in the code.

## 5. Layout
- `src/translation/` — translation stage (paper §4, §8.1): scripts, data, one-command driver.
- `src/grammar_dynamics/` — residual-driven grammar dynamics (paper §5–§8.2): source, tests, tools, expected results.
- `tests/`, `experiments/`, `examples/`, `results/`, `tools/` — top-level pointers (see the `README.md` in each).
- `docs/` — licence status, Zenodo metadata draft, correspondence tables.
- `manuscript/` — placeholder (the paper is not part of this release candidate).
- `SHA256SUMS.txt` — checksums of all files.

## 6. How to run (step by step, no programming knowledge needed)
1. Open a terminal and `cd` into this folder.
2. Check: `python3 --version` (must be 3.12 or newer).
3. Run everything that is quick: `bash tools/run_quick_check.sh` (about 1–2 minutes plus the translation driver).

### Tests (51 tests + mutation check)
`bash src/grammar_dynamics/run_all.sh` — expected: all test files pass, then `mutation check: detected (OK)`.

### Translation stage (22 required items)
`python3 -I -B src/translation/scripts/run_repro.py /tmp/ufmt_translation_out` — expected last line: `MATH items: 22, PASS: 22, FAIL: 0`. Byte-identity notes may differ across environments; mathematical content must match.

### Translation-stage self-tests (optional, about 4 minutes)
`python3 -I -B src/translation/scripts/test_repro_driver.py` (9 failure-detection scenarios of the driver) and `python3 -I -B src/translation/scripts/test_fixture_sensitivity.py` (the text fixture `src/translation/data/gate1_text/UFMT-LW-003_Gate1_public_fixture.md` is damaged 13 ways; each must be detected). Expected: all scenarios behave as specified / `ALL DETECTED`.

### Reduced experiment run
`RGD_QUICK=1 RUN_EXPERIMENTS=1 bash src/grammar_dynamics/run_all.sh` — smaller seeds/budgets; **numbers do not equal the paper's**. Use it only to check that the code runs.

### Full experiment run (about 654 s on the reference machine; 2218 s on the independent Windows machine)
Copy `src/grammar_dynamics/results/units` to `results/units_reference`, then `RUN_EXPERIMENTS=1 bash src/grammar_dynamics/run_all.sh`; an interrupted run can be resumed with `RESUME=1`. Compare with `python3 -I -B src/grammar_dynamics/tools/compare_runs.py <reference> <new>`. Agreement is judged on semantic content (7/7 units); byte identity is not expected (0/7 in the independent run, because of environment fields).

## 7. Expected key results
Translation: S3 6,400 cases; S4 497,664 cases (feasible 321,840; infeasible 175,824; D*=B′ 305,252; strict 16,588; violations 0); guaranteed verdicts 74,654 with no violations; Gate-2 tests 24/24.
Grammar dynamics: self tests 51/51; independent tests 51/51; independent experiment reproduction 7/7 semantic; mutation check detects 2 ψ-omission mutants; B1-U and RGD reach the same 198 pairs in 6 blocks. Common-metric timings are in the paper (§8.2); no superiority claim is made.

## 8. Independent reproduction record
Implementer self-check: Ubuntu 24.04.5 / Python 3.13 (654 s). Independent rerun: Windows / CPython 3.12 (2218.3 s): semantic 7/7, byte 0/7. Independent Linux/WSL rerun was **not** performed (access denied). Independent rerun is not independent implementation and not peer review.

## 9. Environment dependence
Wall times depend on the machine; JSON environment fields differ; floating-point timing values are never compared.

## 10. Limitations
See paper §7 and §9: finite instances; leakage may be present or absent depending on typing; non-emptiness of leaked sets not guaranteed; properties 6, 7, 10 unresolved; no musical-naturalness evaluation.

## 11. Citation
See `CITATION.cff`. No DOI is cited because none exists yet.

## 12. License
Code: MIT (`LICENSE`). Original documents and figures: CC BY 4.0 (`LICENSE-DOCS.md`). Own data: CC BY 4.0 (`LICENSE-DATA.md`); third-party material is not included. See `docs/LICENSES_STATUS.md`.

## 13. Zenodo DOI
Not issued. (Field to be filled after archiving.)
