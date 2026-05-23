import subprocess
import os
import stat
import threading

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

def run_wc(args, stdin=None, binary_stdin=None):
    """Run the uutils wc binary.

    Use `stdin` (str) for text input.
    Use `binary_stdin` (bytes) when feeding raw binary data (e.g. invalid UTF-8).
    Returns (stdout_str, stderr_str, returncode).
    """
    cmd = [WC_PATH, "wc"] + args
    if binary_stdin is not None:
        result = subprocess.run(
            cmd, input=binary_stdin, capture_output=True
        )
        stdout = result.stdout.decode("latin-1").strip()
        stderr = result.stderr.decode("latin-1").strip()
    else:
        result = subprocess.run(
            cmd, input=stdin, capture_output=True,
            text=True, encoding="utf-8", errors="replace"
        )
        stdout = result.stdout.strip()
        stderr = result.stderr.strip()
    return stdout, stderr, result.returncode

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

# ---------------------------------------------------------------------------
# Section 7: Edge Case Bug-Finding Tests
# ---------------------------------------------------------------------------
results_md += """
---

## 7. Edge Case Bug-Finding Tests

These tests probe known edge cases from POSIX and our Lean 4 theorems.
Each test includes a POSIX pass/fail assessment.

"""

def posix_label(passed: bool) -> str:
    return "**POSIX PASS**" if passed else "**POSIX FAIL**"

# --- 7.1 -c and -m together (mutual exclusion) ---
results_md += "### 7.1 `-c` and `-m` together (POSIX mutual exclusion)\n\n"
results_md += "POSIX synopsis: `wc [-c|-m] [-lw]` — `-c` and `-m` are mutually exclusive.\n\n"
out_cm, err_cm, code_cm = run_wc(["-c", "-m"], stdin="hello\n")
results_md += f"Command: `echo 'hello' | wc -c -m`  \n"
results_md += f"stdout: `{out_cm}`  \nstderr: `{err_cm}`  \nexit code: `{code_cm}`\n\n"
if code_cm != 0:
    results_md += f"Assessment: {posix_label(True)} — uutils rejected conflicting flags with a non-zero exit.\n\n"
elif err_cm:
    results_md += f"Assessment: {posix_label(False)} — uutils produced an error message but still exited 0; POSIX requires exit > 0 on error.\n\n"
else:
    results_md += f"Assessment: {posix_label(False)} — uutils silently accepted both `-c` and `-m` and produced output `{out_cm}`; this is a POSIX violation (the flags are mutually exclusive).\n\n"

# --- 7.2 Non-UTF-8 input with -m ---
results_md += "### 7.2 Non-UTF-8 input with `-m` (character count on invalid bytes)\n\n"
results_md += "POSIX: behavior is undefined for non-UTF-8 in the POSIX locale. Implementations must not crash.\n\n"
invalid_utf8_path = os.path.join(TEST_DIR, "invalid_utf8.bin")
with open(invalid_utf8_path, "wb") as f:
    f.write(b'\xff\xfe\x41\n')  # invalid UTF-8 prefix + 'A' + newline
out_inv, err_inv, code_inv = run_wc(["-m", invalid_utf8_path])
results_md += f"File contents (hex): `ff fe 41 0a`  \n"
results_md += f"Command: `wc -m invalid_utf8.bin`  \n"
results_md += f"stdout: `{out_inv}`  \nstderr: `{err_inv}`  \nexit code: `{code_inv}`\n\n"
if code_inv != 0 and not out_inv:
    results_md += f"Assessment: uutils returned an error. Acceptable if locale is strict UTF-8.\n\n"
else:
    results_md += f"Assessment: uutils reported `{out_inv.split()[0] if out_inv.split() else '?'}` character(s). No crash = basic robustness OK. Verify the count is reasonable.\n\n"

# --- 7.3 Null bytes in input ---
results_md += "### 7.3 Null bytes in input\n\n"
results_md += ("POSIX: null byte (\\x00) is NOT whitespace. "
               "Expected: 1 line, 1 word, 12 bytes for `hello\\x00world\\n`.\n"
               "Bug: if wc treats \\x00 as whitespace, word count = 2.\n\n")
null_path = os.path.join(TEST_DIR, "null_bytes.bin")
with open(null_path, "wb") as f:
    f.write(b'hello\x00world\n')
out_null, err_null, code_null = run_wc([null_path])
results_md += f"File contents (hex): `68 65 6c 6c 6f 00 77 6f 72 6c 64 0a` (hello\\x00world\\n)\n"
results_md += f"Command: `wc null_bytes.bin`  \n"
results_md += f"stdout: `{out_null}`  \nstderr: `{err_null}`  \nexit code: `{code_null}`\n\n"
null_parts = out_null.split()
if len(null_parts) >= 3:
    null_lines = null_parts[0]
    null_words = null_parts[1]
    null_bytes = null_parts[2]
    expected_lines, expected_words, expected_bytes = "1", "1", "12"
    lines_ok = null_lines == expected_lines
    words_ok = null_words == expected_words
    bytes_ok  = null_bytes == expected_bytes
    results_md += f"Parsed: lines={null_lines}, words={null_words}, bytes={null_bytes}\n"
    results_md += f"- Lines: {posix_label(lines_ok)} (got {null_lines}, expected {expected_lines})\n"
    results_md += f"- Words: {posix_label(words_ok)} (got {null_words}, expected {expected_words})"
    if not words_ok and null_words == "2":
        results_md += " ← **BUG: null byte treated as whitespace, splitting word!**"
    results_md += f"\n- Bytes: {posix_label(bytes_ok)} (got {null_bytes}, expected {expected_bytes})\n\n"
else:
    results_md += f"Could not parse output: `{out_null}`\n\n"

# --- 7.4 File does not exist (exit code) ---
results_md += "### 7.4 File does not exist (POSIX exit code)\n\n"
results_md += "POSIX: exit > 0 when any file cannot be read.\n\n"
out_ne, err_ne, code_ne = run_wc(["/nonexistent/file.txt"])
results_md += f"Command: `wc /nonexistent/file.txt`  \n"
results_md += f"stdout: `{out_ne}`  \nstderr: `{err_ne}`  \nexit code: `{code_ne}`\n\n"
if code_ne != 0:
    results_md += f"Assessment: {posix_label(True)} — exit code {code_ne} (non-zero, as required).\n\n"
else:
    results_md += f"Assessment: {posix_label(False)} — exit code 0 despite missing file. **POSIX violation.**\n\n"

# --- 7.5 Directory as input (exit code) ---
results_md += "### 7.5 Directory as input (POSIX exit code)\n\n"
results_md += "POSIX: wc on a directory operand should report an error and exit > 0.\n\n"
out_dir, err_dir, code_dir = run_wc(["/tmp"])
results_md += f"Command: `wc /tmp`  \n"
results_md += f"stdout: `{out_dir}`  \nstderr: `{err_dir}`  \nexit code: `{code_dir}`\n\n"
if code_dir != 0:
    results_md += f"Assessment: {posix_label(True)} — exit code {code_dir} (non-zero, directory rejected).\n\n"
else:
    results_md += f"Assessment: {posix_label(False)} — exit code 0 for directory input. **POSIX violation.**\n\n"

# --- 7.6 stdin via '-' operand ---
results_md += "### 7.6 Stdin via `-` operand\n\n"
results_md += ('POSIX: "If a file operand is \'-\' and the implementation treats the \'-\' as '
               'meaning standard input, the standard input shall be used." '
               'The filename label in output should be \'-\'.\n\n')
out_dash, err_dash, code_dash = run_wc(["-"], stdin="hello world\n")
results_md += f"Command: `echo 'hello world' | wc -`  \n"
results_md += f"stdout: `{out_dash}`  \nstderr: `{err_dash}`  \nexit code: `{code_dash}`\n\n"
dash_parts = out_dash.split()
if len(dash_parts) >= 4 and dash_parts[-1] == "-":
    results_md += f"Assessment: {posix_label(True)} — output includes '-' as filename label.\n\n"
elif len(dash_parts) == 3:
    results_md += (f"Assessment: {posix_label(False)} — '-' operand present but no filename label "
                   f"in output; POSIX may require the label '-'.\n\n")
else:
    results_md += f"Assessment: output `{out_dash}` — manual review needed.\n\n"

# --- 7.7 Mixed valid/invalid files (exit code) ---
results_md += "### 7.7 Mixed valid/invalid files (POSIX exit code)\n\n"
results_md += ("POSIX: exit > 0 if ANY file fails, even if other files were read successfully. "
               "uutils should still print counts for the valid file.\n\n")
valid_path = os.path.join(TEST_DIR, "standard.txt")
out_mix, err_mix, code_mix = run_wc([valid_path, "/nonexistent/file.txt"])
results_md += f"Command: `wc standard.txt /nonexistent/file.txt`  \n"
results_md += f"stdout: `{out_mix}`  \nstderr: `{err_mix}`  \nexit code: `{code_mix}`\n\n"
printed_valid = "standard.txt" in out_mix
if code_mix != 0 and printed_valid:
    results_md += f"Assessment: {posix_label(True)} — exit {code_mix} (non-zero) and still printed counts for valid file.\n\n"
elif code_mix == 0:
    results_md += f"Assessment: {posix_label(False)} — exit 0 despite one file missing. **POSIX violation.**\n\n"
else:
    results_md += f"Assessment: exit {code_mix} (non-zero OK), but did not print counts for valid file — partially non-compliant.\n\n"

# --- 7.8 -c and -m both present on unicode file ---
results_md += "### 7.8 `-c` and `-m` both set on a Unicode file\n\n"
results_md += ("When both -c and -m are given, POSIX does not define the behavior. "
               "This test documents which flag wins in uutils and whether the conflict is flagged.\n\n")
unicode_path = os.path.join(TEST_DIR, "unicode_multibyte.txt")
out_cm2, err_cm2, code_cm2 = run_wc(["-c", "-m", unicode_path])
out_c_only, _, _ = run_wc(["-c", unicode_path])
out_m_only, _, _ = run_wc(["-m", unicode_path])
results_md += f"Command: `wc -c -m unicode_multibyte.txt`  \n"
results_md += f"stdout: `{out_cm2}`  \nstderr: `{err_cm2}`  \nexit code: `{code_cm2}`\n\n"
results_md += f"For reference:\n"
results_md += f"- `wc -c unicode_multibyte.txt` → `{out_c_only}`\n"
results_md += f"- `wc -m unicode_multibyte.txt` → `{out_m_only}`\n\n"
c_val = out_c_only.split()[0] if out_c_only.split() else "?"
m_val = out_m_only.split()[0] if out_m_only.split() else "?"
cm_val = out_cm2.split()[0] if out_cm2.split() else "?"
if code_cm2 != 0:
    results_md += f"Assessment: {posix_label(True)} — uutils rejected the conflicting flags.\n\n"
elif cm_val == c_val:
    results_md += (f"Assessment: {posix_label(False)} — exit 0; `-m` was silently ignored, `-c` won "
                   f"(output {cm_val} = byte count {c_val}). POSIX violation: should reject or warn.\n\n")
elif cm_val == m_val:
    results_md += (f"Assessment: {posix_label(False)} — exit 0; `-c` was silently ignored, `-m` won "
                   f"(output {cm_val} = char count {m_val}). POSIX violation: should reject or warn.\n\n")
else:
    results_md += f"Assessment: exit 0, output {cm_val} (neither pure byte count {c_val} nor char count {m_val}) — manual review needed.\n\n"

# ---------------------------------------------------------------------------
# Section 8: Syscall-Level Tests
# open() / read() / write() / exit() edge cases
# ---------------------------------------------------------------------------
results_md += """
---

## 8. Syscall-Level Tests

These tests probe OS-level behavior: `open()` errors, `read()` on unusual file types,
`write()` failure (broken pipe), and exit code correctness under each condition.
Each maps to a theorem in `WcSyscall.lean`.

"""

# --- 8.1 open() → EACCES: permission denied ---
results_md += "### 8.1 `open()` → EACCES: permission denied\n\n"
results_md += ("POSIX: if `open()` returns EACCES, wc must print an error to stderr "
               "and exit > 0. Maps to `error_implies_failure` theorem.\n\n")
denied_path = os.path.join(TEST_DIR, "denied.txt")
with open(denied_path, "w") as f:
    f.write("secret content\n")
os.chmod(denied_path, 0o000)
out_perm, err_perm, code_perm = run_wc([denied_path])
os.chmod(denied_path, 0o644)  # restore so cleanup works
results_md += f"Command: `chmod 000 denied.txt && wc denied.txt`  \n"
results_md += f"stdout: `{out_perm}`  \nstderr: `{err_perm}`  \nexit code: `{code_perm}`\n\n"
if code_perm != 0 and err_perm:
    results_md += f"Assessment: {posix_label(True)} — exit {code_perm} with error on stderr.\n\n"
elif code_perm != 0:
    results_md += f"Assessment: {posix_label(False)} — exit {code_perm} (non-zero OK) but no stderr message.\n\n"
else:
    results_md += f"Assessment: {posix_label(False)} — exit 0 despite EACCES. **POSIX violation.**\n\n"

# --- 8.2 open() → EISDIR on mixed operands: valid file + directory ---
results_md += "### 8.2 `open()` → EISDIR mixed with valid file\n\n"
results_md += ("POSIX: wc must process all operands before exiting, print counts for readable "
               "files, and exit > 0 if any operand fails. Maps to `mixed_results_failure` theorem.\n\n")
standard_path = os.path.join(TEST_DIR, "standard.txt")
out_mix2, err_mix2, code_mix2 = run_wc([standard_path, "/tmp"])
results_md += f"Command: `wc standard.txt /tmp`  \n"
results_md += f"stdout: `{out_mix2}`  \nstderr: `{err_mix2}`  \nexit code: `{code_mix2}`\n\n"
printed_valid2 = "standard.txt" in out_mix2
if code_mix2 != 0 and printed_valid2:
    results_md += f"Assessment: {posix_label(True)} — exit > 0 and still printed counts for valid file.\n\n"
elif code_mix2 == 0:
    results_md += f"Assessment: {posix_label(False)} — exit 0 despite EISDIR on one operand. **POSIX violation.**\n\n"
else:
    results_md += f"Assessment: exit {code_mix2} (non-zero OK) but did not print counts for valid file.\n\n"

# --- 8.3 open() on a dangling symlink ---
results_md += "### 8.3 `open()` on a dangling symlink\n\n"
results_md += "A symlink pointing to a nonexistent target: `open()` should fail with ENOENT.\n\n"
broken_link = os.path.join(TEST_DIR, "broken_link.txt")
if os.path.lexists(broken_link):
    os.unlink(broken_link)
os.symlink("/nonexistent/target.txt", broken_link)
out_sl, err_sl, code_sl = run_wc([broken_link])
os.unlink(broken_link)
results_md += f"Command: `ln -s /nonexistent/target.txt broken_link.txt && wc broken_link.txt`  \n"
results_md += f"stdout: `{out_sl}`  \nstderr: `{err_sl}`  \nexit code: `{code_sl}`\n\n"
if code_sl != 0 and err_sl:
    results_md += f"Assessment: {posix_label(True)} — exit {code_sl} with error on stderr.\n\n"
elif code_sl == 0:
    results_md += f"Assessment: {posix_label(False)} — exit 0 on dangling symlink. **POSIX violation.**\n\n"
else:
    results_md += f"Assessment: exit {code_sl} (non-zero OK) but no stderr message.\n\n"

# --- 8.4 read() from a named pipe (FIFO) ---
results_md += "### 8.4 `read()` from a named pipe (FIFO)\n\n"
results_md += ("POSIX: input files 'may be of any type'. wc must handle FIFOs. "
               "A writer thread feeds known content; wc should count correctly.\n\n")
fifo_path = os.path.join(TEST_DIR, "test.fifo")
if os.path.exists(fifo_path):
    os.unlink(fifo_path)
os.mkfifo(fifo_path)
fifo_content = b"hello world\nfoo bar\n"
def _write_fifo():
    with open(fifo_path, "wb") as f:
        f.write(fifo_content)
t = threading.Thread(target=_write_fifo, daemon=True)
t.start()
out_fifo, err_fifo, code_fifo = run_wc([fifo_path])
t.join(timeout=5)
os.unlink(fifo_path)
results_md += f"FIFO content: `hello world\\nfoo bar\\n` (2 lines, 4 words, 20 bytes)\n"
results_md += f"Command: `mkfifo test.fifo && wc test.fifo` (writer thread feeds content)\n"
results_md += f"stdout: `{out_fifo}`  \nstderr: `{err_fifo}`  \nexit code: `{code_fifo}`\n\n"
fifo_parts = out_fifo.split()
if len(fifo_parts) >= 3 and fifo_parts[0] == "2" and fifo_parts[1] == "4" and fifo_parts[2] == "20":
    results_md += f"Assessment: {posix_label(True)} — correct counts from FIFO (2 lines, 4 words, 20 bytes).\n\n"
elif code_fifo != 0:
    results_md += f"Assessment: {posix_label(False)} — uutils failed to read FIFO (exit {code_fifo}).\n\n"
else:
    results_md += f"Assessment: got `{out_fifo}` — expected 2 lines, 4 words, 20 bytes. Manual review needed.\n\n"

# --- 8.5 write() failure: broken pipe ---
results_md += "### 8.5 `write()` failure: broken pipe\n\n"
results_md += ("POSIX: if wc cannot write to stdout (e.g. downstream process closes the pipe), "
               "wc should exit > 0. This maps to the SIGPIPE / EPIPE behavior.\n\n")
large_path = os.path.join(TEST_DIR, "large.txt")
with open(large_path, "w") as f:
    for i in range(50000):
        f.write("word1 word2 word3 word4 word5\n")
p_wc = subprocess.Popen(
    [WC_PATH, "wc", large_path],
    stdout=subprocess.PIPE, stderr=subprocess.PIPE
)
# head -0 reads 0 lines and immediately closes its stdin → broken pipe for wc
p_head = subprocess.Popen(
    ["head", "-0"], stdin=p_wc.stdout,
    stdout=subprocess.PIPE, stderr=subprocess.PIPE
)
p_wc.stdout.close()
p_head.communicate()
wc_stderr_pipe = p_wc.stderr.read().decode("utf-8", errors="replace").strip()
p_wc.wait()
code_pipe = p_wc.returncode
results_md += f"Command: `wc large.txt | head -0`  \n"
results_md += f"wc stderr: `{wc_stderr_pipe}`  \nwc exit code: `{code_pipe}`\n\n"
# On POSIX systems, SIGPIPE produces exit code 141 (128+13) or the process may exit 0
# The key question: does uutils handle the broken pipe gracefully?
if code_pipe == 0:
    results_md += (f"Assessment: wc exited 0 on broken pipe. On most POSIX systems this should be "
                   f"non-zero (SIGPIPE / exit 141), but some shells suppress it. Manual review needed.\n\n")
elif code_pipe < 0:
    import signal as _signal
    sig = -code_pipe
    sig_name = {v: k for k, v in _signal.__dict__.items() if k.startswith("SIG") and not k.startswith("SIG_")}.get(sig, str(sig))
    results_md += (f"Assessment: {posix_label(True)} — wc was killed by {sig_name} (signal {sig}), "
                   f"Python returncode={code_pipe}. This is correct SIGPIPE handling.\n\n")
else:
    results_md += f"Assessment: {posix_label(True)} — wc exited {code_pipe} (non-zero) on broken pipe.\n\n"

# --- 8.6 read() on all-null-bytes file ---
results_md += "### 8.6 `read()` on a file of all null bytes\n\n"
results_md += ("Null bytes are valid input. Expected: 0 lines, 0 words, N bytes. "
               "Maps to `nullByte_not_whitespace` and `nullByte_byte_count` theorems.\n\n")
all_null_path = os.path.join(TEST_DIR, "all_null.bin")
N_NULLS = 100
with open(all_null_path, "wb") as f:
    f.write(b'\x00' * N_NULLS)
out_an, err_an, code_an = run_wc([all_null_path])
results_md += f"File: {N_NULLS} null bytes\n"
results_md += f"Command: `wc all_null.bin`  \n"
results_md += f"stdout: `{out_an}`  \nstderr: `{err_an}`  \nexit code: `{code_an}`\n\n"
an_parts = out_an.split()
if len(an_parts) >= 3:
    an_lines, an_words, an_bytes = an_parts[0], an_parts[1], an_parts[2]
    # Null bytes are NOT whitespace, so N_NULLS null bytes = 1 word (one maximal non-whitespace run)
    ok = an_lines == "0" and an_words == "1" and an_bytes == str(N_NULLS)
    results_md += (f"Parsed: lines={an_lines}, words={an_words}, bytes={an_bytes}\n"
                   f"Expected: 0 lines, 1 word (null bytes are non-whitespace → one word run), {N_NULLS} bytes\n"
                   f"Assessment: {posix_label(ok)} — "
                   f"{'correct' if ok else f'expected 0 lines, 1 word, {N_NULLS} bytes'}.\n\n")
else:
    results_md += f"Could not parse output: `{out_an}`\n\n"

# --- 8.7 read() on file containing all 256 byte values ---
results_md += "### 8.7 `read()` on a file containing all 256 byte values\n\n"
results_md += ("Robustness test: every possible byte value in one file. "
               "`-c` must report exactly 256 bytes. Maps to `countBytes_ge_countChars` theorem.\n\n")
all_bytes_path = os.path.join(TEST_DIR, "all_bytes.bin")
with open(all_bytes_path, "wb") as f:
    f.write(bytes(range(256)))
out_ab, err_ab, code_ab = run_wc(["-c", all_bytes_path])
ab_val = out_ab.split()[0] if out_ab.split() else "?"
results_md += f"File: bytes 0x00–0xFF (256 bytes)\n"
results_md += f"Command: `wc -c all_bytes.bin`  \n"
results_md += f"stdout: `{out_ab}`  \nstderr: `{err_ab}`  \nexit code: `{code_ab}`\n\n"
ok_ab = ab_val == "256"
results_md += f"Assessment: {posix_label(ok_ab)} — reported {ab_val} bytes (expected 256).\n\n"

# --- 8.8 CRLF line endings: \r must not inflate line count ---
results_md += "### 8.8 CRLF line endings (`\\r\\n`)\n\n"
results_md += ("POSIX wc counts only `\\n` characters. `\\r\\n` should give the same line count "
               "as `\\n` alone. Maps to `crlf_line_count` and `cr_not_a_line` theorems.\n\n")
crlf_path = os.path.join(TEST_DIR, "crlf.bin")
with open(crlf_path, "wb") as f:
    f.write(b"line1\r\nline2\r\nline3\r\n")
out_crlf, err_crlf, _ = run_wc(["-l", crlf_path])
crlf_count = out_crlf.split()[0] if out_crlf.split() else "?"
results_md += f"File: `line1\\r\\nline2\\r\\nline3\\r\\n` (3 CRLF-terminated lines)\n"
results_md += f"Command: `wc -l crlf.bin`  \nstdout: `{out_crlf}`\n\n"
ok_crlf = crlf_count == "3"
if ok_crlf:
    results_md += f"Assessment: {posix_label(True)} — reported {crlf_count} lines (correct: only `\\n` counted).\n\n"
else:
    results_md += (f"Assessment: {posix_label(False)} — reported {crlf_count} lines. "
                   f"If 6, `\\r` was counted as a newline. If 0, neither was. **Potential bug.**\n\n")

# --- 8.9 Large file: integer overflow / accuracy check ---
results_md += "### 8.9 Large file: count accuracy\n\n"
results_md += ("A deterministic large file lets us verify counts precisely. "
               "Tests for integer overflow or off-by-one in byte/word/line accumulators.\n\n")
LINE = "word1 word2 word3 word4 word5\n"
NLINES = 50000
EXPECTED_LINES = NLINES
EXPECTED_WORDS = NLINES * 5
EXPECTED_BYTES = NLINES * len(LINE.encode())
out_lg, err_lg, code_lg = run_wc([large_path])
lg_parts = out_lg.split()
results_md += f"File: {NLINES:,} lines × `{LINE.strip()}` = {EXPECTED_LINES:,} lines, {EXPECTED_WORDS:,} words, {EXPECTED_BYTES:,} bytes\n"
results_md += f"Command: `wc large.txt`  \nstdout: `{out_lg}`\n\n"
if len(lg_parts) >= 3:
    got_l, got_w, got_b = int(lg_parts[0]), int(lg_parts[1]), int(lg_parts[2])
    ok_lg = got_l == EXPECTED_LINES and got_w == EXPECTED_WORDS and got_b == EXPECTED_BYTES
    results_md += (f"Parsed: lines={got_l:,}, words={got_w:,}, bytes={got_b:,}\n"
                   f"Assessment: {posix_label(ok_lg)} — "
                   f"{'all counts correct' if ok_lg else f'expected {EXPECTED_LINES:,}/{EXPECTED_WORDS:,}/{EXPECTED_BYTES:,}'}.\n\n")
else:
    results_md += f"Could not parse output.\n\n"

# --- 8.10 Very long line: buffer boundary robustness ---
results_md += "### 8.10 Very long line (1 MB)\n\n"
results_md += ("A 1 MB line with no internal spaces: should be 1 line, 1 word, 1,000,001 bytes. "
               "Tests for buffer-size assumptions in the read() loop.\n\n")
longline_path = os.path.join(TEST_DIR, "longline.txt")
with open(longline_path, "w") as f:
    f.write("a" * 1_000_000 + "\n")
out_ll, err_ll, code_ll = run_wc([longline_path])
ll_parts = out_ll.split()
results_md += f"File: 1,000,000 × 'a' + '\\n'\n"
results_md += f"Command: `wc longline.txt`  \nstdout: `{out_ll}`\n\n"
if len(ll_parts) >= 3:
    ll_l, ll_w, ll_b = ll_parts[0], ll_parts[1], ll_parts[2]
    ok_ll = ll_l == "1" and ll_w == "1" and ll_b == "1000001"
    results_md += (f"Parsed: lines={ll_l}, words={ll_w}, bytes={ll_b}\n"
                   f"Assessment: {posix_label(ok_ll)} — "
                   f"{'correct' if ok_ll else 'expected 1 line, 1 word, 1000001 bytes'}.\n\n")
else:
    results_md += f"Could not parse output.\n\n"

# --- 8.11 stdin via '-' mixed with a real file operand ---
results_md += "### 8.11 stdin via `-` mixed with a real file operand\n\n"
results_md += ("POSIX: `-` operand reads stdin; when mixed with file operands a total line is required. "
               "Tests that the stdin read and file read are handled independently.\n\n")
out_sfm, err_sfm, code_sfm = run_wc(["-", standard_path], stdin="hello\n")
results_md += f"Command: `echo 'hello' | wc - standard.txt`  \n"
results_md += f"stdout:\n```\n{out_sfm}\n```\nstderr: `{err_sfm}`  \nexit code: `{code_sfm}`\n\n"
has_total_sfm = "total" in out_sfm
has_dash_label = "- " in out_sfm or out_sfm.strip().endswith("-")
if has_total_sfm:
    results_md += f"Assessment: {posix_label(True)} — total line present (required for 2+ operands).\n\n"
else:
    results_md += f"Assessment: {posix_label(False)} — no total line despite 2 operands.\n\n"

# --- 8.12 '-' operand appearing twice (stdin consumed twice?) ---
results_md += "### 8.12 `-` operand appearing twice\n\n"
results_md += ("POSIX is silent on this. The question is whether uutils tries to read stdin twice "
               "(impossible after EOF) or errors. This is an implementation-defined edge case.\n\n")
out_dd, err_dd, code_dd = run_wc(["-", "-"], stdin="hello world\n")
results_md += f"Command: `echo 'hello world' | wc - -`  \n"
results_md += f"stdout:\n```\n{out_dd}\n```\nstderr: `{err_dd}`  \nexit code: `{code_dd}`\n\n"
dd_lines = out_dd.strip().splitlines()
results_md += (f"Assessment: got {len(dd_lines)} output line(s). "
               f"First `-` reads stdin (correct); second `-` likely gets EOF (0 counts) or error. "
               f"No POSIX requirement violated either way — documenting behavior.\n\n")

# --- 8.13 Single file: no total line ---
results_md += "### 8.13 Single file operand: no total line\n\n"
results_md += ("POSIX: 'an additional line shall be written' only when MORE THAN ONE file is specified. "
               "With a single file, no total line should appear.\n\n")
out_single, _, _ = run_wc([standard_path])
has_total_single = "total" in out_single
results_md += f"Command: `wc standard.txt`  \nstdout: `{out_single}`\n\n"
results_md += (f"Assessment: {posix_label(not has_total_single)} — "
               f"{'no total line (correct)' if not has_total_single else '**total line present for single file — POSIX violation**'}.\n\n")

# Write the final results file
with open("/Users/mac/wc_test/uutils_test_results.md", "w") as f:
    f.write(results_md)

print("Tests completed and uutils_test_results.md generated successfully!")
