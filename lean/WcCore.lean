/-!
# WcCore.lean
## POSIX `wc` Core Specification

This file defines the core semantic model of POSIX `wc` in Lean 4 and
proves foundational invariants about the relationships between line counts,
word counts, character counts, and byte counts.

POSIX reference: https://pubs.opengroup.org/onlinepubs/9699919799/utilities/wc.html

Shell tests to cross-check against uutils:
  /Users/mac/coreutils/target/debug/coreutils wc <file>
  /Users/mac/coreutils/target/debug/coreutils wc -m <file>   # char count
  /Users/mac/coreutils/target/debug/coreutils wc -c <file>   # byte count
-/

namespace WcSpec

/-!
## Core Definitions
-/

/-- POSIX whitespace characters: space, tab, newline, vertical tab, form feed, carriage return -/
def isWhitespace (c : Char) : Bool :=
  c == ' ' || c == '\t' || c == '\n' || c == '\x0B' || c == '\x0C' || c == '\r'

/-- Count newline characters. POSIX: "count <newline> characters" -/
def countLines (input : List Char) : Nat :=
  (input.filter (· == '\n')).length

/-- Count characters (Unicode code points, -m flag) -/
def countChars (input : List Char) : Nat :=
  input.length

/-- Auxiliary for word counting: tracks whether we are currently inside a word.
    `b` = true means we are inside a word. -/
def countWordsAux (input : List Char) (b : Bool) : Nat :=
  match input with
  | [] => 0
  | c :: cs =>
    if isWhitespace c then
      countWordsAux cs false
    else
      -- transition from whitespace (or start) into a word
      (if b then 0 else 1) + countWordsAux cs true

/-- Count words. A word is a maximal non-whitespace sequence. -/
def countWords (input : List Char) : Nat :=
  countWordsAux input false

/-- Number of UTF-8 bytes used to encode a Unicode code point. -/
def charUTF8Len (c : Char) : Nat :=
  let n := c.val.toNat  -- toNat so omega can reason about it
  if n < 0x80 then 1
  else if n < 0x800 then 2
  else if n < 0x10000 then 3
  else 4

/-- Count bytes (UTF-8 encoding length, -c flag).
    We use map+sum (not foldl) so that cons and append lemmas are trivial via simp. -/
def countBytes (input : List Char) : Nat :=
  (input.map charUTF8Len).sum

/-!
## Helper Lemmas
-/

/-- Every character requires at least 1 UTF-8 byte. -/
lemma charUTF8Len_pos (c : Char) : 1 ≤ charUTF8Len c := by
  unfold charUTF8Len
  split_ifs <;> omega

/-- countBytes of an empty list is 0. -/
@[simp] lemma countBytes_nil : countBytes [] = 0 := by
  simp [countBytes]

/-- countBytes of a cons cell unfolds to head-byte-length + tail-bytes. -/
@[simp] lemma countBytes_cons (c : Char) (cs : List Char) :
    countBytes (c :: cs) = charUTF8Len c + countBytes cs := by
  simp [countBytes, List.sum_cons]

/-- The combined auxiliary lemma: countWordsAux never exceeds input length,
    regardless of the current-in-word flag `b`. -/
lemma countWordsAux_le_length (input : List Char) (b : Bool) :
    countWordsAux input b ≤ input.length := by
  induction input generalizing b with
  | nil => simp [countWordsAux]
  | cons c cs ih =>
    simp only [countWordsAux, List.length_cons]
    split_ifs with hw
    · -- c is whitespace, recurse with b=false
      have := ih false
      omega
    · -- c is not whitespace
      cases b with
      | true =>
        -- already in a word: add 0, recurse with b=true
        simp only [ite_true]
        have := ih true
        omega
      | false =>
        -- entering a word: add 1, recurse with b=true
        simp only [ite_false]
        have := ih true
        omega

/-!
## Theorems
-/

/-- **Theorem 1**: Line count is at most character count.
    Every newline contributes to lines AND to chars. -/
theorem countLines_le_countChars (input : List Char) :
    countLines input ≤ countChars input := by
  simp only [countLines, countChars]
  exact List.length_filter_le _ _

/-- **Theorem 2**: Word count is at most character count.
    Each word transition requires at least one non-whitespace character. -/
theorem countWords_le_countChars (input : List Char) :
    countWords input ≤ countChars input := by
  simp only [countWords, countChars]
  exact countWordsAux_le_length input false

/-- **Theorem 3**: Byte count is at least character count.
    Each character encodes to ≥ 1 byte in UTF-8. -/
theorem countBytes_ge_countChars (input : List Char) :
    countBytes input ≥ countChars input := by
  simp only [countChars]
  induction input with
  | nil => simp [countBytes]
  | cons c cs ih =>
    simp only [List.length_cons, countBytes_cons]
    have hpos : 1 ≤ charUTF8Len c := charUTF8Len_pos c
    omega

/-- **Theorem 4**: Line counting is additive over concatenation. -/
theorem countLines_append (a b : List Char) :
    countLines (a ++ b) = countLines a + countLines b := by
  simp [countLines, List.filter_append, List.length_append]

/-- **Theorem 5**: Byte counting is additive over concatenation. -/
theorem countBytes_append (a b : List Char) :
    countBytes (a ++ b) = countBytes a + countBytes b := by
  simp [countBytes, List.map_append, List.sum_append]

/-- **Theorem 6**: Word counting is NOT always additive.
    Splitting a single word at its midpoint yields 2 from the parts
    but only 1 from the whole.

    Concrete counterexample: "hello" ++ "world" = "helloworld"
    countWords "helloworld" = 1
    countWords "hello" + countWords "world" = 1 + 1 = 2
-/
theorem countWords_not_always_additive :
    ∃ (a b : List Char),
      countWords (a ++ b) ≠ countWords a + countWords b := by
  exact ⟨['h','e','l','l','o'], ['w','o','r','l','d'], by decide⟩

end WcSpec
