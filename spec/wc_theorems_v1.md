# Lean 4 Formal Specification and Theorems for `wc` (v1 — historical)

> **Superseded.** This was the initial markdown draft. The canonical, compilable Lean 4 source is in `lean/` (WcCore.lean, WcEdgeCases.lean, WcFlags.lean, WcSyscall.lean). Theorem 2 here has an unresolved `sorry` that is fixed in `lean/WcCore.lean`.

This document contains a formal representation of the POSIX `wc` utility specification in Lean 4. It models the core counting properties and states/proves mathematical properties (theorems) that any compliant implementation of `wc` must satisfy.

---

## 1. Core Types and Definitions

We represent the input file as a list of Unicode characters (`List Char`).

```lean
import Init.Data.List
import Init.Data.Char

namespace WcSpec

-- POSIX defines a word as a non-zero-length string of characters delimited by white space.
-- White space is defined by LC_CTYPE (commonly matches standard space, tab, newline, carriage return, etc.)
def isWhitespace (c : Char) : Bool :=
  c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\x0b' || c == '\x0c'

-- 1. LINE COUNT: The number of <newline> characters ('\n')
def countLines (input : List Char) : Nat :=
  input.filter (fun c => c == '\n') |>.length

-- 2. CHARACTER COUNT: The number of Unicode characters in the input
def countChars (input : List Char) : Nat :=
  input.length

-- 3. WORD COUNT: The number of whitespace-delimited words
-- We define word counting using a simple recursive state-machine.
def countWordsAux (input : List Char) (inWord : Bool) : Nat :=
  match input with
  | [] => 0
  | c :: cs =>
    if isWhitespace c then
      countWordsAux cs false
    else
      if inWord then
        countWordsAux cs true
      else
        1 + countWordsAux cs true

def countWords (input : List Char) : Nat :=
  countWordsAux input false

-- 4. BYTE COUNT: The number of bytes under UTF-8 encoding.
-- We model this by defining a character's UTF-8 byte length representation.
def charToUTF8ByteCount (c : Char) : Nat :=
  let val := c.toNat
  if val < 0x80 then 1
  else if val < 0x800 then 2
  else if val < 0x10000 then 3
  else 4

def countBytes (input : List Char) : Nat :=
  input.map charToUTF8ByteCount |>.sum

end WcSpec
```

---

## 2. Fundamental Theorems

Below are key structural invariants that any correct implementation of `wc` must satisfy.

### Theorem 1: Lines $\le$ Characters
The line count is always less than or equal to the total character count.

```lean
theorem countLines_le_countChars (input : List Char) :
    countLines input ≤ countChars input := by
  induction input with
  | nil =>
    -- Base case: empty input -> 0 <= 0
    simp [countLines, countChars]
  | cons c cs ih =>
    -- Inductive step
    simp [countLines, countChars]
    split
    · -- case c == '\n'
      have h1 : (cs.filter (fun c => c == '\n')).length + 1 ≤ cs.length + 1 := Nat.succ_le_succ ih
      exact h1
    · -- case c != '\n'
      have h2 : (cs.filter (fun c => c == '\n')).length ≤ cs.length + 1 := Nat.le_succ_of_le ih
      exact h2
```

### Theorem 2: Words $\le$ Characters
The word count can never exceed the total character count.

```lean
-- Helper lemma: countWordsAux with inWord = true is <= list length
lemma countWordsAux_le_length_true (input : List Char) :
    countWordsAux input true ≤ input.length := by
  induction input with
  | nil => simp [countWordsAux]
  | cons c cs ih =>
    simp [countWordsAux]
    split
    · -- c is whitespace
      -- countWordsAux cs false <= cs.length + 1
      -- We need lemma: countWordsAux cs false <= cs.length
      sorry
    · -- c is not whitespace
      -- countWordsAux cs true <= cs.length + 1, follows from ih
      exact Nat.le_succ_of_le ih

-- Helper lemma: countWordsAux with inWord = false is <= list length
lemma countWordsAux_le_length_false (input : List Char) :
    countWordsAux input false ≤ input.length := by
  induction input with
  | nil => simp [countWordsAux]
  | cons c cs ih =>
    simp [countWordsAux]
    split
    · -- c is whitespace
      -- countWordsAux cs false <= cs.length + 1
      exact Nat.le_succ_of_le ih
    · -- c is not whitespace
      -- 1 + countWordsAux cs true <= cs.length + 1, follows from countWordsAux_le_length_true
      have h_true := countWordsAux_le_length_true cs
      exact Nat.succ_le_succ h_true

theorem countWords_le_countChars (input : List Char) :
    countWords input ≤ countChars input := by
  exact countWordsAux_le_length_false input
```

### Theorem 3: Bytes $\ge$ Characters (UTF-8)
In UTF-8, the byte count is always greater than or equal to the character count because every Unicode character occupies at least 1 byte.

```lean
theorem countBytes_ge_countChars (input : List Char) :
    countBytes input ≥ countChars input := by
  induction input with
  | nil =>
    simp [countBytes, countChars]
  | cons c cs ih =>
    simp [countBytes, countChars]
    -- Since charToUTF8ByteCount c >= 1 for all characters:
    have h_c_ge_1 : charToUTF8ByteCount c ≥ 1 := by
      simp [charToUTF8ByteCount]
      split <;> decide
    -- Add the inductive hypothesis
    exact Nat.add_le_add h_c_ge_1 ih
```

### Theorem 4: Additivity of Line Counting
Combining two files (or inputs) yields a line count equal to the sum of their individual line counts.

```lean
theorem countLines_append (input1 input2 : List Char) :
    countLines (input1 ++ input2) = countLines input1 + countLines input2 := by
  simp [countLines, List.filter_append]
```

### Theorem 5: Additivity of Byte Counting
The byte count of appended inputs is the sum of their individual byte counts.

```lean
theorem countBytes_append (input1 input2 : List Char) :
    countBytes (input1 ++ input2) = countBytes input1 + countBytes input2 := by
  simp [countBytes, List.map_append, List.sum_append]
```

---

## 3. Options Flag Behavior Invariant

Let's represent the `wc` options flag record:

```lean
structure WcOptions where
  c : Bool -- count bytes
  m : Bool -- count characters
  l : Bool -- count lines
  w : Bool -- count words
```

According to POSIX: "When any option is specified, wc shall report only the information requested by the specified options." 

Let's define a formatting function representing what is displayed:

```lean
inductive WcField
  | Lines (n : Nat)
  | Words (n : Nat)
  | Chars (n : Nat)
  | Bytes (n : Nat)
  deriving DecidableEq, Repr

def formatOutputFields (opt : WcOptions) (input : List Char) : List WcField :=
  let fields := []
  -- POSIX: If the -m option is specified, characters replaces the <bytes> field
  -- If both -c and -m are active, the behavior can vary, but typically last-one-wins or both.
  -- POSIX syntax is wc [-c|-m] [-lw], meaning -c and -m are mutually exclusive.
  let fields := if opt.l then fields ++ [WcField.Lines (countLines input)] else fields
  let fields := if opt.w then fields ++ [WcField.Words (countWords input)] else fields
  let fields := if opt.m then fields ++ [WcField.Chars (countChars input)]
                else if opt.c then fields ++ [WcField.Bytes (countBytes input)]
                else fields
  -- POSIX default if no options specified: Lines, Words, Bytes
  if !opt.c && !opt.m && !opt.l && !opt.w then
    [WcField.Lines (countLines input), WcField.Words (countWords input), WcField.Bytes (countBytes input)]
  else
    fields
```

### Theorem 6: Default Behavior Completeness
If no options are specified, the default fields output contains exactly the line count, word count, and byte count in that order.

```lean
theorem default_behavior_correct (input : List Char) :
    formatOutputFields ⟨false, false, false, false⟩ input =
    [WcField.Lines (countLines input), WcField.Words (countWords input), WcField.Bytes (countBytes input)] := by
  simp [formatOutputFields]
```
