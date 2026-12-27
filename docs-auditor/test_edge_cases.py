import unittest
from docs_auditor import audit_text, main
class Edge(unittest.TestCase):
    def rules(self,text,**kw): return [f.rule for f in audit_text(text,**kw)[0]]
    def test_empty_doc(self):
        self.assertIn("empty-doc",self.rules(""))
    def test_fence_with_info_string(self):
        self.assertNotIn("code-lang",self.rules("# T\n\n```python linenums\nx=1\n```\n"))
    def test_inline_code_no_false_positive(self):
        self.assertNotIn("todo",self.rules("# T\n\nUse `TODO` marker and `[x](nope.md)` in code.\n"))
        self.assertNotIn("broken-link",self.rules("# T\n\nUse `[x](nope.md)` in code.\n"))
    def test_url_encoded_link(self):
        import tempfile,os
        with tempfile.TemporaryDirectory() as d:
            open(os.path.join(d,"my file.md"),"w").close()
            self.assertNotIn("broken-link",self.rules("# T\n\n[x](my%20file.md)\n",base_dir=d))
    def test_missing_file_exit_2(self):
        self.assertEqual(main(["/nonexistent/x.md"]),2)
    def test_unclosed_fence_and_score_floor(self):
        findings,score=audit_text("# T\n\n```\n"+"x "*200+"\n")
        self.assertIn("unclosed-fence",[f.rule for f in findings]); self.assertGreaterEqual(score,0)
if __name__=="__main__": unittest.main(verbosity=2)
