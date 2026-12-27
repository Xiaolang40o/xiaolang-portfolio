#!/usr/bin/env python3
"""api_validator 单元测试（标准库 unittest + 本地 mock 服务器）。
运行：python3 -m unittest test_api_validator -v
"""
import threading
import unittest
from http.server import ThreadingHTTPServer

from api_validator import _MockHandler, check_endpoint, demo_config, get_path, run_config


class TestGetPath(unittest.TestCase):
    def test_nested_dict(self):
        self.assertEqual(get_path({"a": {"b": 2}}, "a.b"), (True, 2))

    def test_list_index(self):
        self.assertEqual(get_path({"roles": ["agent", "admin"]}, "roles.1"), (True, "admin"))

    def test_missing(self):
        self.assertEqual(get_path({"a": 1}, "a.b.c"), (False, None))


class TestEndpoints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), _MockHandler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def test_health_passes(self):
        r = check_endpoint({"name": "health", "url": f"{self.base}/health",
                            "expect_fields": {"status": "ok"},
                            "require_fields": ["version"]})
        self.assertTrue(r["ok"], r)

    def test_wrong_field_fails(self):
        r = check_endpoint({"name": "broken", "url": f"{self.base}/broken",
                            "expect_fields": {"status": "ok"}})
        self.assertFalse(r["ok"])

    def test_expected_404_passes(self):
        r = check_endpoint({"name": "404", "url": f"{self.base}/nope",
                            "expect_status": 404,
                            "expect_fields": {"error": "not found"}})
        self.assertTrue(r["ok"], r)

    def test_post_body_echo(self):
        r = check_endpoint({"name": "echo", "method": "POST", "url": f"{self.base}/echo",
                            "body": {"x": 1}, "expect_status": 201,
                            "expect_fields": {"received.x": 1}})
        self.assertTrue(r["ok"], r)

    def test_unreachable_host_fails_not_crashes(self):
        r = check_endpoint({"name": "down", "url": "http://127.0.0.1:1/"}, timeout=2)
        self.assertFalse(r["ok"])

    def test_demo_config_summary(self):
        report = run_config(demo_config(self.base))
        self.assertEqual(report["total"], 5)
        self.assertEqual(report["passed"], 4)   # 1 个故意失败的演示端点
        self.assertEqual(report["failed"], 1)


if __name__ == "__main__":
    unittest.main()
