# wc formal verification — Apart Research Hackathon

Finding real bugs in [uutils/coreutils](https://github.com/uutils/coreutils) `wc` using Lean 4 formal verification.

**Approach:** POSIX spec → Lean 4 theorems → empirical tests against uutils → confirmed bugs → patches

Read [`SUMMARY.md`](SUMMARY.md) for the full writeup, methodology, and results.

---

## Bugs found

| Bug | Repro | Status |
|-----|-------|--------|
| `-c` and `-m` accepted together (POSIX mutual exclusion violated) | `echo hello \| wc -c -m` → exit 0, no error | Confirmed |
| `-c` silently ignored when combined with `-m` on unicode input | `wc -c -m unicode.txt` → `-m` wins, no warning | Confirmed |

---

## Running the tests

Requires the uutils binary built at `/Users/mac/coreutils/target/debug/coreutils`.  
To build it: `cd ~/coreutils && cargo build`.

```bash
python3 run_tests.py
# Results written to uutils_test_results.md
```

`test_files/` is created and populated at runtime — it is gitignored.

---

## Building the Lean proofs

Requires [elan](https://github.com/leanprover/elan) (the Lean version manager).

```bash
curl https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh -sSf | sh
cd lean
lake build
```

The toolchain (`leanprover/lean4:v4.14.0`) is pinned in `lean/lean-toolchain`.

---

## Repo layout

```
spec/
  wc_posix_spec.md      POSIX wc specification (source of truth)
  wc_theorems_v1.md     Initial theorems in markdown (historical; superseded by lean/)

lean/
  lakefile.lean         Lake build file
  lean-toolchain        Lean version pin
  WcCore.lean           Core model: isWhitespace, countLines/Words/Bytes/Chars + 6 theorems
  WcEdgeCases.lean      13 edge case theorems (null bytes, CRLF, whitespace, overflow bounds)
  WcFlags.lean          Flag model: -c/-m mutual exclusion, output field ordering
  WcSyscall.lean        OS-level model: FileResult, ExitStatus, exit code theorems

run_tests.py            Test runner — 21 tests across 8 sections
uutils_test_results.md  Latest test output (regenerate with run_tests.py)
SUMMARY.md              Full writeup: methodology, proof notes, all results
```
