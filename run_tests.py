import subprocess
import os

WC_PATH = "/Users/mac/coreutils/target/debug/coreutils"
TEST_DIR = "/Users/mac/wc_test/test_files"
os.makedirs(TEST_DIR, exist_ok=True)

test_cases = [
    {
        "name": "empty",
        "content": "",
        "desc": "An empty file to check if counts are all 0"
    },
    {
        "name": "standard",
        "content": "Hello World\nThis is a test.\n",
        "desc": "A standard file with two lines, six words, and two newlines"
    },
    {
        "name": "no_trailing_newline",
        "content": "Hello World",
        "desc": "A file without a trailing newline. Since POSIX wc counts <newline> characters, line count should be 0, but words=2, chars/bytes=11."
    },
    {
        "name": "weird_whitespace",
        "content": "  Hello   \t\n  World \r\n",
        "desc": "Multiple spaces, tabs, and carriage returns to check POSIX whitespace word boundary rules."
    },
    {
        "name": "unicode_multibyte",
        "content": "Hello 🦀! Bonjour ✨.\n",
        "desc": "Contains non-ASCII Unicode characters. The crab '🦀' is 1 character but 4 UTF-8 bytes. The sparkle '✨' is 1 character but 3 UTF-8 bytes. Characters should be different from bytes."
    }
]

# Write test files
for tc in test_cases:
    path = os.path.join(TEST_DIR, f"{tc['name']}.txt")
    # write content in utf-8
    with open(path, "w", encoding="utf-8") as f:
        f.write(tc["content"])

def run_wc(args, stdin=None):
    cmd = [WC_PATH, "wc"] + args
    result = subprocess.run(cmd, input=stdin, capture_output=True, text=True, encoding="utf-8")
    return result.stdout.strip(), result.stderr.strip(), result.returncode

results_md = """# uutils coreutils `wc` Test Results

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
"""

for tc in test_cases:
    name = tc['name']
    path = os.path.join(TEST_DIR, f"{name}.txt")
    out, err, code = run_wc([path])
    results_md += f"| **{name}** | {tc['desc']} | `wc {name}.txt` | `{out}` |\n"

results_md += "\n---\n\n## 3. Deep-Dive Theorem Invariant Verification\n\n"

for tc in test_cases:
    name = tc['name']
    path = os.path.join(TEST_DIR, f"{name}.txt")
    
    # 1. Get counts
    out_default, _, _ = run_wc([path])
    out_chars, _, _ = run_wc(["-m", path])
    out_bytes, _, _ = run_wc(["-c", path])
    out_words, _, _ = run_wc(["-w", path])
    out_lines, _, _ = run_wc(["-l", path])
    
    # Extract numbers from output
    # uutils output format is typically: "lines words bytes path"
    parts = out_default.split()
    lines = int(parts[0])
    words = int(parts[1])
    bytes_c = int(parts[2])
    
    chars = int(out_chars.split()[0])
    
    results_md += f"### Case `{name}`\n"
    results_md += f"- **Content (escaped):** `{repr(tc['content'])}`\n"
    results_md += f"- **uutils counts:** Lines: `{lines}`, Words: `{words}`, Characters: `{chars}`, Bytes: `{bytes_c}`\n"
    
    # Invariant Checks
    thm1_status = "PASSED" if lines <= chars else "FAILED"
    thm2_status = "PASSED" if words <= chars else "FAILED"
    thm3_status = "PASSED" if bytes_c >= chars else "FAILED"
    
    results_md += f"  - **Theorem 1 (Lines <= Chars):** {lines} <= {chars} ... **{thm1_status}**\n"
    results_md += f"  - **Theorem 2 (Words <= Chars):** {words} <= {chars} ... **{thm2_status}**\n"
    results_md += f"  - **Theorem 3 (Bytes >= Chars):** {bytes_c} >= {chars} ... **{thm3_status}**\n"
    results_md += "\n"

# Verify Option Filtering (Theorem 6 & POSIX requested information)
results_md += """---

## 4. Option Flag Filtering Verification

According to POSIX: *"When any option is specified, wc shall report only the information requested by the specified options."*

Let's verify this on `unicode_multibyte.txt`:
"""

unicode_path = os.path.join(TEST_DIR, "unicode_multibyte.txt")

# Test individual options
opt_tests = [
    (["-l"], "Lines only"),
    (["-w"], "Words only"),
    (["-c"], "Bytes only"),
    (["-m"], "Characters only"),
    (["-lw"], "Lines and Words"),
    (["-mw"], "Characters and Words"),
    (["-mlw"], "Characters, Words, and Lines")
]

results_md += "| Command | Expected Output Fields | Actual uutils Output | Status |\n"
results_md += "| :--- | :--- | :--- | :--- |\n"

for args, desc in opt_tests:
    out, _, _ = run_wc(args + [unicode_path])
    parts = out.split()
    # Remove path from actual output to focus on numbers
    numeric_out = " ".join(parts[:-1])
    
    # Verify field counts
    expected_field_count = len(args[0]) - 1 # e.g. -lw is 2 fields
    if len(args[0]) == 2:
        expected_field_count = 1
    elif len(args[0]) == 3:
        expected_field_count = 2
    elif len(args[0]) == 4:
        expected_field_count = 3
        
    actual_field_count = len(parts) - 1
    status = "PASSED" if actual_field_count == expected_field_count else "FAILED"
    results_md += f"| `wc {' '.join(args)}` | {desc} ({expected_field_count} fields) | `{numeric_out}` | **{status}** |\n"

# Verify Multiple File Total Line
results_md += """
---

## 5. Multiple File Aggregation Validation

According to POSIX: *"If more than one input file operand is specified, an additional line shall be written... the word total (in the POSIX locale) shall be written instead of a pathname and the total of each column shall be written as appropriate."*

Running `wc` with multiple files: `wc standard.txt empty.txt unicode_multibyte.txt`
"""

paths = [os.path.join(TEST_DIR, "standard.txt"), os.path.join(TEST_DIR, "empty.txt"), os.path.join(TEST_DIR, "unicode_multibyte.txt")]
out, _, _ = run_wc(paths)
results_md += f"\n```\n{out}\n```\n"

if "total" in out:
    results_md += "\n- **Total Line POSIX compliance:** **PASSED** (found word 'total' at the end of the output).\n"
else:
    results_md += "\n- **Total Line POSIX compliance:** **FAILED** (could not find 'total').\n"

# Verify Standard Input (STDIN)
results_md += """
---

## 6. Standard Input (STDIN) Verification

According to POSIX: *"If no input file operands are specified, no name shall be written and no <blank> characters preceding the pathname shall be written."*

Let's feed standard input to uutils `wc`:
"""

out, _, _ = run_wc([], stdin="This is standard input text.")
results_md += f"\nCommand: `echo \"This is standard input text.\" | wc`  \nOutput: `{out}`\n"

# Since no file was passed, the output should just be the numbers without a file name
parts = out.split()
if len(parts) == 3: # lines, words, bytes
    results_md += "\n- **STDIN Formatting POSIX compliance:** **PASSED** (only numbers were output, no file path or trailing space).\n"
else:
    results_md += "\n- **STDIN Formatting POSIX compliance:** **FAILED** (unexpected fields or trailing path name).\n"

# Write the final results file
with open("/Users/mac/wc_test/uutils_test_results.md", "w") as f:
    f.write(results_md)

print("Tests completed and uutils_test_results.md generated successfully!")
