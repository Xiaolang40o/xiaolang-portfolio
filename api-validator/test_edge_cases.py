import unittest
from api_validator import check_endpoint, run_config, get_path
class Edge(unittest.TestCase):
    def test_file_scheme_refused(self):
        r=check_endpoint({"url":"file:///etc/passwd"})
        self.assertFalse(r["ok"]); self.assertIn("scheme",r["checks"][0]["detail"])
    def test_missing_url_no_crash(self):
        self.assertFalse(check_endpoint({})["ok"])
        self.assertFalse(check_endpoint("junk")["ok"])
    def test_bad_config_no_crash(self):
        self.assertEqual(run_config({"endpoints":"junk"})["total"],0)
        self.assertEqual(run_config([1,2])["total"],0)
    def test_bool_int_strict(self):
        from api_validator import _strict_eq
        self.assertFalse(_strict_eq(True,1)); self.assertTrue(_strict_eq(1,1.0))
    def test_get_path_edges(self):
        self.assertEqual(get_path({"a":[1]},"a.5"),(False,None))
        self.assertEqual(get_path(None,"a"),(False,None))
        self.assertEqual(get_path({"a":1},""),(False,None))
    def test_unreachable_host_fails_not_crashes(self):
        r=check_endpoint({"url":"http://127.0.0.1:1/x"},timeout=2)
        self.assertFalse(r["ok"])
if __name__=="__main__": unittest.main(verbosity=2)
