/-!
# WcSyscall.lean
## POSIX `wc` Exit Status and OS-Level Behavior

This file models the OS-level interface of `wc`: file reading results
and POSIX exit status requirements.

POSIX: "The wc utility shall exit with a value of 0 if no error occurred.
        Otherwise, it shall exit with a value > 0."
       "If an error occurs reading any input file, the standard error shall
        be used to report the error and wc shall not exit until it has
        processed all input files."

Key testable property: if ANY file operand fails, exit status MUST be > 0,
even if other files were processed successfully.

Shell tests:
  /Users/mac/coreutils/target/debug/coreutils wc /nonexistent/file.txt
  echo $?   # POSIX: must be > 0

  /Users/mac/coreutils/target/debug/coreutils wc /tmp standard.txt /nonexistent/file.txt
  echo $?   # POSIX: must be > 0, but uutils should still print counts for standard.txt

  # stdin via '-' operand:
  echo "hello world" | /Users/mac/coreutils/target/debug/coreutils wc -
  # Expected: counts from stdin with "-" as the filename label

  # stdin with no operands:
  echo "hello world" | /Users/mac/coreutils/target/debug/coreutils wc
  # Expected: counts from stdin with NO filename label
-/

import WcCore

namespace WcSpec.Syscall

open WcSpec

/-!
## Data Structures
-/

/-- The result of attempting to open and read a file operand. -/
inductive FileResult
  | ok : List Char → FileResult      -- file was readable; content returned
  | notFound : FileResult            -- ENOENT
  | permDenied : FileResult          -- EACCES
  | isDirectory : FileResult         -- EISDIR
  | readError : FileResult           -- EIO or similar
  deriving Repr

/-- POSIX exit status codes (simplified to success / failure). -/
inductive ExitStatus
  | success : ExitStatus   -- exit code 0
  | failure : ExitStatus   -- exit code > 0
  deriving DecidableEq, Repr

/-- True if a FileResult represents an OS error. -/
def isError : FileResult → Bool
  | FileResult.ok _ => false
  | _ => true

/-- POSIX exit status: failure if any result is an error. -/
def wcExitStatus (results : List FileResult) : ExitStatus :=
  if results.any isError then ExitStatus.failure else ExitStatus.success

/-!
## Theorems
-/

/-- **Theorem 1**: If `results.any isError = true`, exit status is failure. -/
theorem error_implies_failure (results : List FileResult)
    (h : results.any isError = true) :
    wcExitStatus results = ExitStatus.failure := by
  simp [wcExitStatus, h]

/-- **Theorem 2**: If all results are successful, exit status is success.

    Proof sketch: `results.any isError = false` iff `results.all (¬isError) = true`.
    We use `List.any_eq_false` which states `l.any p = false ↔ ∀ x ∈ l, p x = false`.
-/
theorem all_ok_implies_success (results : List FileResult)
    (h : results.all (fun r => !isError r) = true) :
    wcExitStatus results = ExitStatus.success := by
  simp only [wcExitStatus]
  -- Convert: any isError = false, so the if-condition is false
  have hany : results.any isError = false := by
    rw [List.any_eq_false]
    intro r hr
    have := List.all_iff_forall.mp h r hr
    simp only [Bool.not_eq_true'] at this
    exact this
  simp [hany]

/-- **Theorem 3**: A single ENOENT result causes exit failure. -/
theorem single_error_means_failure :
    wcExitStatus [FileResult.notFound] = ExitStatus.failure := by decide

/-- **Theorem 4**: A single successful read causes exit success. -/
theorem single_ok_means_success (content : List Char) :
    wcExitStatus [FileResult.ok content] = ExitStatus.success := by
  simp [wcExitStatus, isError]

/-- **Theorem 5** (Key bug-finding theorem): Mixed results (some ok, some error)
    MUST produce failure, even though some files were processed successfully.

    POSIX: "wc shall not exit until it has processed all input files" and
           "exit with a value > 0" if any error occurred.

    Shell test:
      /Users/mac/coreutils/target/debug/coreutils wc standard.txt /nonexistent/file.txt
      echo $?
      # POSIX requires: exit > 0 (failure)
      # Bug: if uutils exits 0 here, it violates POSIX.
-/
theorem mixed_results_failure (content : List Char) :
    wcExitStatus [FileResult.ok content, FileResult.notFound] = ExitStatus.failure := by
  simp [wcExitStatus, isError]

/-!
## Stdin Behavior (POSIX specification notes)

POSIX: "If no file operands are specified, the standard input shall be used."
POSIX: "If a file operand is '-' and the implementation treats the '-' as
        meaning standard input, the standard input shall be used."

These properties cannot be proven in pure Lean (they require IO semantics),
but they are captured here as specification comments to guide empirical testing.

Shell test 1 — stdin, no operands:
  echo "hello world" | /Users/mac/coreutils/target/debug/coreutils wc
  # Expected output format: "      1       2      12"   (no filename)

Shell test 2 — stdin via '-' operand:
  echo "hello world" | /Users/mac/coreutils/target/debug/coreutils wc -
  # Expected output format: "      1       2      12 -"  (filename is "-")

Shell test 3 — stdin mixed with file operands:
  echo "hello" | /Users/mac/coreutils/target/debug/coreutils wc - standard.txt
  # Expected: counts for "-" (stdin), counts for standard.txt, and a total line

The distinction between "no filename label" (no operands) and "-" label (with '-' operand)
is a POSIX compliance detail that uutils may or may not implement correctly.
-/

end WcSpec.Syscall
