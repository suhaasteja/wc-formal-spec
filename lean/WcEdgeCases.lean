/-!
# WcEdgeCases.lean
## POSIX `wc` Edge Case Theorems

These theorems capture edge cases that are known to cause bugs in `wc`
implementations. Each theorem is cross-referenced with a shell test that
can be run against the uutils binary.

Shell test prefix: /Users/mac/coreutils/target/debug/coreutils wc
-/

import WcCore

namespace WcSpec.EdgeCases

open WcSpec

/-!
## Empty Input
-/

/-- Empty input yields zero lines. -/
theorem empty_lines_zero : countLines [] = 0 := by
  simp [countLines]

/-- Empty input yields zero words. -/
theorem empty_words_zero : countWords [] = 0 := by
  simp [countWords, countWordsAux]

/-- Empty input yields zero bytes. -/
theorem empty_bytes_zero : countBytes [] = 0 := by
  simp [countBytes]

/-!
## Newline Edge Cases

Shell test: printf "no newline" | /Users/mac/coreutils/target/debug/coreutils wc -l
Expected: 0 lines (POSIX counts '\n' characters, not logical lines)

Shell test: printf "\r" | /Users/mac/coreutils/target/debug/coreutils wc -l
Expected: 0 lines ('\r' alone is NOT a newline in POSIX wc)

Shell test: printf "\r\n" | /Users/mac/coreutils/target/debug/coreutils wc -l
Expected: 1 line (only the '\n' is counted)
-/

/-- If no '\n' appears in input, line count is zero. -/
theorem countLines_no_newlines (input : List Char) (h : '\n' ∉ input) :
    countLines input = 0 := by
  simp only [countLines]
  have hfilt : (input.filter (· == '\n')) = [] := by
    induction input with
    | nil => simp
    | cons c cs ih =>
      simp only [List.mem_cons, not_or] at h
      obtain ⟨hc, hcs⟩ := h
      simp only [List.filter_cons]
      have hneq : (c == '\n') = false := by
        simp only [beq_eq_false_iff_ne]
        exact fun heq => hc heq
      simp [hneq, ih hcs]
  simp [hfilt]

/-- '\r\n' sequence counts as exactly 1 line. -/
theorem crlf_line_count :
    countLines ['\r', '\n'] = 1 ∧
    countLines ['\r', '\n', '\r', '\n'] = 2 := by
  decide

/-- '\r' alone does NOT count as a line (POSIX only counts '\n'). -/
theorem cr_not_a_line : countLines ['\r'] = 0 := by decide

/-!
## Whitespace Edge Cases

Shell test: printf "   \t\t\n  " | /Users/mac/coreutils/target/debug/coreutils wc -w
Expected: 0 words (all whitespace, no words)
-/

/-- A string consisting entirely of whitespace has zero words. -/
theorem countWords_all_whitespace :
    countWords [' ', '\t', '\n', ' '] = 0 := by decide

/-!
## Null Byte Edge Cases

POSIX does not define null byte as whitespace. A null byte should NOT split words.

Shell test: printf "hello\x00world\n" | /Users/mac/coreutils/target/debug/coreutils wc
Expected: 1 line, 1 word, 12 bytes
Bug to detect: if wc treats '\x00' as whitespace, word count = 2.

Shell test: printf "\x00" | /Users/mac/coreutils/target/debug/coreutils wc -c
Expected: 1 byte
-/

/-- Null byte counts as 1 byte. -/
theorem nullByte_byte_count : countBytes ['\x00'] = 1 := by decide

/-- Null byte counts as 1 character. -/
theorem nullByte_char_count : countChars ['\x00'] = 1 := by decide

/-- Null byte is NOT classified as whitespace in our model. -/
theorem nullByte_not_whitespace : isWhitespace '\x00' = false := by decide

/-- Null byte should NOT split words: "hello\x00world" is ONE word. -/
theorem nullByte_word_count :
    countWords ['h','e','l','l','o','\x00','w','o','r','l','d'] = 1 := by decide

/-!
## Byte / Char Relationship Bounds

These hold for all inputs and are proven by structural induction.
-/

/-- Byte count is at most 4× character count (UTF-8 max 4 bytes per code point). -/
theorem bytes_le_four_times_chars (input : List Char) :
    countBytes input ≤ 4 * countChars input := by
  simp only [countChars]
  induction input with
  | nil => simp [countBytes]
  | cons c cs ih =>
    simp only [List.length_cons, countBytes_cons]
    have hle : charUTF8Len c ≤ 4 := by
      unfold charUTF8Len
      split_ifs <;> omega
    omega

/-!
## Word Count Additivity Failure (Boundary Splitting)

Word counting fails to be additive when a split falls inside a word.
This is important for streaming/chunked processing implementations.

Shell test: printf "helloworld" | /Users/mac/coreutils/target/debug/coreutils wc -w
Expected: 1 word (no internal split)

If an implementation splits the stream at byte 5 and counts each half:
  "hello" → 1 word
  "world" → 1 word
  total → 2 words   ← BUG: overcounts by 1
-/

/-- There exists a split where word count additivity fails (boundary split case).
    Concretely: countWords "helloworld" = 1 but countWords "hello" + countWords "world" = 2.

    The proof is non-trivial for the *general* statement that streaming wc must
    carry state across chunk boundaries. The existential version follows from
    `countWords_not_always_additive` in WcCore.
-/
theorem multifile_words_additive_split :
    ∃ (a b : List Char),
      countWords (a ++ b) < countWords a + countWords b := by
  -- Concrete: "hello" ++ "world" gives 1 word, not 1+1=2
  exact ⟨['h','e','l','l','o'], ['w','o','r','l','d'], by decide⟩

end WcSpec.EdgeCases
