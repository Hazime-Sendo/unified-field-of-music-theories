# Reproduction instructions (for a reader who is not a programmer)
Requirements: Python 3.8 or newer (no extra packages). Tested by the author with Python 3.13.18 on Linux. A Windows run of this driver has NOT been performed by the author (Not Verified).

1. Open a terminal in the folder `src/translation` of this repository (the folder that contains `scripts/` and `data/`).
2. Check the files. Linux/macOS: `sha256sum -c SHA256SUMS.txt` (run in the repository root). Windows PowerShell: `Get-FileHash <file> -Algorithm SHA256` and compare with the line in SHA256SUMS.txt.
3. Run. Linux/macOS: `python3 -I -B scripts/run_repro.py repro_output`. Windows: `py -3 -I -B scripts\run_repro.py repro_output`.
4. Expected last line: `MATH items: 22, PASS: 22, FAIL: 0 | BYTES notes: 2 | ENV notes: 0 | exit code 0` (see `data/repro_record/EXPECTED_OUTPUT.md`). On another Python version `ENV notes: 1` is normal.

## Result classes and exit codes
- MATH items: numbers, counts, states and verdicts. All must PASS. A failure gives exit code 1.
- BYTES items: byte-level equality of result files. Informational. Line-ending (LF/CRLF) differences are reported here, never as failures.
- ENV items: environment metadata that legitimately differs between machines. Only the fields listed in `ENV_FIELDS` in `run_repro.py` (currently `_summary/python` of the Gate 1 results) are excluded from the math comparison, and each difference is printed.
- Exit codes: 0 all required checks pass; 1 mathematical mismatch; 2 a required file is missing; 3 runtime error.
- The driver runs child scripts with `-X utf8 -I -B`, reads and writes files as UTF-8, and keeps the console output ASCII-safe.

## Failure-detection tests
`python3 -I -B scripts/test_repro_driver.py` (about 3 minutes) runs the driver on scratch copies with deliberate faults and checks that each is classified correctly. The tests do not weaken the driver's checks.

## What the scripts are
- `scripts/gate2/`: Gate 2 candidate01 code, tests and baselines, byte-identical to the approved package (hashes in `data/pinned_hashes.json`).
- `scripts/gate1/`: Gate 1 correct01 check scripts, unchanged.
- `scripts/run_repro.py`, `scripts/compare_results.py`, `scripts/test_repro_driver.py`: the driver, the comparison tool and the driver tests. They only call and compare. No approved code was changed.
- `data/original_results/`: original result files used as references; `data/approved_numbers.json`: approved counts.

## Comparing result files
`python3 scripts/compare_results.py A B [--env-field PATH ...]` reports separately: byte equality, byte equality after the only normalization (CRLF and lone CR to LF), JSON semantic equality, equality of mathematical content after dropping only the listed environment paths, and the list of environment differences.
