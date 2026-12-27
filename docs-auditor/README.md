# Markdown Docs Auditor (stdlib-only)

Audit Markdown documentation quality. No dependencies, Python 3.8+.
Outputs graded findings (error/warning/info) with line numbers and a 0-100 score.

Checks: broken relative links/images, fenced code blocks without a language
tag, heading level skips, multiple/missing H1, images without alt text,
TODO/FIXME leftovers, over-long lines, trailing whitespace, unclosed fences.
Content inside code blocks is ignored.

## Usage
```bash
python3 docs_auditor.py demo.md
# == demo.md: score 67/100, 6 finding(s)
#   [ERROR] line 5: relative target 'nope.md' does not exist (broken-link)
#   [WARNING] line 3: heading level jumps from H1 to H3 (heading-skip)
#   ...
```
Exit code 1 if any error-severity finding. As a library:
`from docs_auditor import audit_file; findings, score = audit_file("README.md")`.

## Tests
```bash
python3 -m unittest test_docs_auditor -v   # 5 tests
```
