/-!
# WcFlags.lean
## POSIX `wc` Flag and Output Field Specification

This file models the output selection behavior controlled by `wc` flags
and proves correctness properties about the output field ordering.

POSIX synopsis: wc [-c|-m] [-lw] [file...]

Key constraint: `-c` (bytes) and `-m` (chars) are MUTUALLY EXCLUSIVE.
POSIX does not define behavior when both are given simultaneously.

Shell test for mutual exclusion violation:
  echo "hello" | /Users/mac/coreutils/target/debug/coreutils wc -c -m
  # If uutils accepts both without error → POSIX violation
-/

import WcCore

namespace WcSpec.Flags

open WcSpec

/-!
## Data Structures
-/

/-- The set of flags that control `wc` output. -/
structure WcOptions where
  countBytes : Bool  -- -c flag: count bytes
  countChars : Bool  -- -m flag: count characters (Unicode code points)
  countLines : Bool  -- -l flag: count lines (newlines)
  countWords : Bool  -- -w flag: count words
  deriving Repr

/-- POSIX validity: [-c|-m] means the two flags are mutually exclusive. -/
def validOptions (opt : WcOptions) : Prop :=
  ¬(opt.countBytes ∧ opt.countChars)

/-- The typed output fields that `wc` can emit. -/
inductive WcField
  | Lines (n : Nat)
  | Words (n : Nat)
  | Chars (n : Nat)
  | Bytes (n : Nat)
  deriving DecidableEq, Repr

/-!
## Output Computation

POSIX output order: lines, words, bytes/chars
When no options are specified, the default is: lines words bytes.
-/

/-- Compute the sequence of output fields for a given option set and input. -/
def outputFields (opt : WcOptions) (input : List Char) : List WcField :=
  let ls := if opt.countLines then [WcField.Lines (countLines input)] else []
  let ws := if opt.countWords then [WcField.Words (countWords input)] else []
  let bs := if opt.countChars then [WcField.Chars (countChars input)]
            else if opt.countBytes then [WcField.Bytes (countBytes input)]
            else []
  -- POSIX default (no flags): output lines, words, bytes
  if !opt.countLines && !opt.countWords && !opt.countBytes && !opt.countChars then
    [WcField.Lines (countLines input),
     WcField.Words (countWords input),
     WcField.Bytes (countBytes input)]
  else
    ls ++ ws ++ bs

/-!
## Theorems
-/

/-- **Theorem 1**: With all flags false (default mode), output is [Lines, Words, Bytes]. -/
theorem default_output_correct (input : List Char) :
    outputFields ⟨false, false, false, false⟩ input =
    [WcField.Lines (countLines input),
     WcField.Words (countWords input),
     WcField.Bytes (countBytes input)] := by
  simp [outputFields]

/-- **Theorem 2**: With only `-l` set, output is exactly [Lines count]. -/
theorem l_only_output (input : List Char) :
    outputFields ⟨false, false, true, false⟩ input =
    [WcField.Lines (countLines input)] := by
  simp [outputFields]

/-- **Theorem 3**: When `-m` is set and `-c` is not, output contains Chars, not Bytes.
    Concretely: the output field list contains a Chars entry. -/
theorem m_flag_gives_chars (opt : WcOptions) (input : List Char)
    (hm : opt.countChars = true) (hc : opt.countBytes = false) :
    WcField.Chars (countChars input) ∈ outputFields opt input := by
  simp only [outputFields, hm, hc]
  simp only [ite_true, ite_false]
  -- result is ls ++ ws ++ [Chars ...]
  cases opt.countLines <;> cases opt.countWords <;>
  simp [List.mem_append, List.mem_cons, List.mem_nil_iff]

/-- **Theorem 4**: POSIX synopsis says [-c|-m], so any valid option set cannot
    have both countBytes and countChars set to true. -/
theorem cm_exclusive_posix (opt : WcOptions) (hvalid : validOptions opt) :
    ¬(opt.countBytes = true ∧ opt.countChars = true) := hvalid

/-- **Theorem 5**: The option set {-c=true, -m=true} is not valid under POSIX. -/
theorem cm_both_set_is_invalid : ¬validOptions ⟨true, true, false, false⟩ := by
  simp [validOptions]

end WcSpec.Flags
