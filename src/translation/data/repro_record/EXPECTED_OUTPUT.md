# Expected output of `python3 -I -B scripts/run_repro.py OUT`
Last line on success:
```
MATH items: 22, PASS: 22, FAIL: 0 | BYTES notes: 2 | ENV notes: 0 | exit code 0
```
Exit codes: 0 all required (MATH) checks pass; 1 a mathematical mismatch; 2 a required file is missing; 3 a runtime error.
BYTES notes (LF/CRLF or formatting differences) and ENV notes (for example the Python version string in the Gate 1 results) are reported but do not change the exit code.
On a different Python version, `ENV notes: 1` is expected and the exit code stays 0. Runtime about 20 s. See REPRO_RECORD.md.
