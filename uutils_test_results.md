# uutils coreutils `wc` Test Results

This document presents the empirical validation of the `uutils` Rust implementation of `wc` against the POSIX specification and the properties defined in our Lean 4 formalization.

---

## 1. Test Environment
- **uutils Version:** `wc (uutils coreutils) 0.8.0`
- **Compiler/Tool:** `cargo 1.95.0`
- **Host OS:** macOS (26.3)

---

## 2. Test Cases & Validation of Lean 4 Theorems

Below, we run the compiled uutils `wc` binary on various inputs and check if they adhere to the Lean 4 invariants.

| Test Case Name | Input Description | Command Run | Output (Lines, Words, Bytes, Path) |
| :--- | :--- | :--- | :--- |
| **empty** | An empty file to check if counts are all 0 | `wc empty.txt` | `0 0 0 /Users/mac/wc_test/test_files/empty.txt` |
| **standard** | A standard file with two lines, six words, and two newlines | `wc standard.txt` | `2  6 28 /Users/mac/wc_test/test_files/standard.txt` |
| **no_trailing_newline** | A file without a trailing newline. Since POSIX wc counts <newline> characters, line count should be 0, but words=2, chars/bytes=11. | `wc no_trailing_newline.txt` | `0  2 11 /Users/mac/wc_test/test_files/no_trailing_newline.txt` |
| **weird_whitespace** | Multiple spaces, tabs, and carriage returns to check POSIX whitespace word boundary rules. | `wc weird_whitespace.txt` | `2  2 22 /Users/mac/wc_test/test_files/weird_whitespace.txt` |
| **unicode_multibyte** | Contains non-ASCII Unicode characters. The crab '🦀' is 1 character but 4 UTF-8 bytes. The sparkle '✨' is 1 character but 3 UTF-8 bytes. Characters should be different from bytes. | `wc unicode_multibyte.txt` | `1  4 25 /Users/mac/wc_test/test_files/unicode_multibyte.txt` |

---

## 3. Deep-Dive Theorem Invariant Verification

### Case `empty`
- **Content (escaped):** `''`
- **uutils counts:** Lines: `0`, Words: `0`, Characters: `0`, Bytes: `0`
  - **Theorem 1 (Lines <= Chars):** 0 <= 0 ... **PASSED**
  - **Theorem 2 (Words <= Chars):** 0 <= 0 ... **PASSED**
  - **Theorem 3 (Bytes >= Chars):** 0 >= 0 ... **PASSED**

### Case `standard`
- **Content (escaped):** `'Hello World\nThis is a test.\n'`
- **uutils counts:** Lines: `2`, Words: `6`, Characters: `28`, Bytes: `28`
  - **Theorem 1 (Lines <= Chars):** 2 <= 28 ... **PASSED**
  - **Theorem 2 (Words <= Chars):** 6 <= 28 ... **PASSED**
  - **Theorem 3 (Bytes >= Chars):** 28 >= 28 ... **PASSED**

### Case `no_trailing_newline`
- **Content (escaped):** `'Hello World'`
- **uutils counts:** Lines: `0`, Words: `2`, Characters: `11`, Bytes: `11`
  - **Theorem 1 (Lines <= Chars):** 0 <= 11 ... **PASSED**
  - **Theorem 2 (Words <= Chars):** 2 <= 11 ... **PASSED**
  - **Theorem 3 (Bytes >= Chars):** 11 >= 11 ... **PASSED**

### Case `weird_whitespace`
- **Content (escaped):** `'  Hello   \t\n  World \r\n'`
- **uutils counts:** Lines: `2`, Words: `2`, Characters: `22`, Bytes: `22`
  - **Theorem 1 (Lines <= Chars):** 2 <= 22 ... **PASSED**
  - **Theorem 2 (Words <= Chars):** 2 <= 22 ... **PASSED**
  - **Theorem 3 (Bytes >= Chars):** 22 >= 22 ... **PASSED**

### Case `unicode_multibyte`
- **Content (escaped):** `'Hello 🦀! Bonjour ✨.\n'`
- **uutils counts:** Lines: `1`, Words: `4`, Characters: `20`, Bytes: `25`
  - **Theorem 1 (Lines <= Chars):** 1 <= 20 ... **PASSED**
  - **Theorem 2 (Words <= Chars):** 4 <= 20 ... **PASSED**
  - **Theorem 3 (Bytes >= Chars):** 25 >= 20 ... **PASSED**

---

## 4. Option Flag Filtering Verification

According to POSIX: *"When any option is specified, wc shall report only the information requested by the specified options."*

Let's verify this on `unicode_multibyte.txt`:
| Command | Expected Output Fields | Actual uutils Output | Status |
| :--- | :--- | :--- | :--- |
| `wc -l` | Lines only (1 fields) | `1` | **PASSED** |
| `wc -w` | Words only (1 fields) | `4` | **PASSED** |
| `wc -c` | Bytes only (1 fields) | `25` | **PASSED** |
| `wc -m` | Characters only (1 fields) | `20` | **PASSED** |
| `wc -lw` | Lines and Words (2 fields) | `1 4` | **PASSED** |
| `wc -mw` | Characters and Words (2 fields) | `4 20` | **PASSED** |
| `wc -mlw` | Characters, Words, and Lines (3 fields) | `1 4 20` | **PASSED** |

---

## 5. Multiple File Aggregation Validation

According to POSIX: *"If more than one input file operand is specified, an additional line shall be written... the word total (in the POSIX locale) shall be written instead of a pathname and the total of each column shall be written as appropriate."*

Running `wc` with multiple files: `wc standard.txt empty.txt unicode_multibyte.txt`

```
2  6 28 /Users/mac/wc_test/test_files/standard.txt
 0  0  0 /Users/mac/wc_test/test_files/empty.txt
 1  4 25 /Users/mac/wc_test/test_files/unicode_multibyte.txt
 3 10 53 total
```

- **Total Line POSIX compliance:** **PASSED** (found word 'total' at the end of the output).

---

## 6. Standard Input (STDIN) Verification

According to POSIX: *"If no input file operands are specified, no name shall be written and no <blank> characters preceding the pathname shall be written."*

Let's feed standard input to uutils `wc`:

Command: `echo "This is standard input text." | wc`  
Output: `0       5      28`

- **STDIN Formatting POSIX compliance:** **PASSED** (only numbers were output, no file path or trailing space).
