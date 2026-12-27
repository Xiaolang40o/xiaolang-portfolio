#!/usr/bin/env python3
import os, tempfile, unittest
from docs_auditor import audit_text

CLEAN = """# Title

## Section

Some text with a [link](https://example.com) and ![alt](https://example.com/i.png).

```python
print("hi")
```
"""

DIRTY = """# Title

### Skipped level

[broken](missing-file.md) and ![](pic.png)

```
no language tag
```

TODO: finish this section.
"""

class TestAuditor(unittest.TestCase):
    def test_clean_scores_100(self):
        findings, score = audit_text(CLEAN)
        self.assertEqual(findings, [])
        self.assertEqual(score, 100)

    def test_dirty_findings(self):
        findings, score = audit_text(DIRTY)
        rules = {f.rule for f in findings}
        self.assertTrue({"heading-skip", "broken-link", "img-alt",
                         "code-lang", "todo"} <= rules)
        self.assertLess(score, 100)
        self.assertTrue(any(f.severity == "error" for f in findings))

    def test_existing_relative_link_ok(self):
        with tempfile.TemporaryDirectory() as d:
            open(os.path.join(d, "other.md"), "w").close()
            findings, _ = audit_text("# T\n\n[ok](other.md)\n", base_dir=d)
            self.assertEqual(findings, [])

    def test_unclosed_fence_and_missing_h1(self):
        findings, _ = audit_text("## No H1\n\n```python\ncode\n")
        rules = {f.rule for f in findings}
        self.assertIn("unclosed-fence", rules)
        self.assertIn("missing-h1", rules)

    def test_code_block_content_ignored(self):
        text = "# T\n\n```markdown\n# not a heading\nTODO inside code\n```\n"
        findings, score = audit_text(text)
        self.assertEqual(findings, [])
        self.assertEqual(score, 100)

if __name__ == "__main__":
    unittest.main(verbosity=2)
