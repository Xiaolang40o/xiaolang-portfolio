#!/usr/bin/env python3
"""webhook_tester 单元测试（标准库 unittest）。
运行：python3 -m unittest test_webhook_tester -v
"""
import json
import unittest

from webhook_tester import WebhookReceiver, sign

SECRET = "test-secret"


def body(payload):
    return json.dumps(payload).encode()


class TestReceiver(unittest.TestCase):
    def setUp(self):
        self.rx = WebhookReceiver(SECRET)

    def deliver(self, payload, secret=SECRET, sig=True):
        b = body(payload)
        return self.rx.handle(b, sign(secret, b) if sig else None)

    def test_valid_event_processed(self):
        code, rec = self.deliver({"id": "e1", "type": "payment.succeeded", "seq": 1})
        self.assertEqual(code, 200)
        self.assertTrue(rec["processed"])
        self.assertEqual(len(self.rx.processed), 1)

    def test_duplicate_acknowledged_not_reprocessed(self):
        self.deliver({"id": "e1", "seq": 1})
        code, rec = self.deliver({"id": "e1", "seq": 1})
        self.assertEqual(code, 200)          # 仍回 200，避免发送方重试风暴
        self.assertTrue(rec["duplicate"])
        self.assertEqual(len(self.rx.processed), 1)

    def test_bad_signature_rejected(self):
        code, rec = self.deliver({"id": "e1", "seq": 1}, secret="attacker")
        self.assertEqual(code, 401)
        self.assertFalse(rec["signature_ok"])
        self.assertEqual(len(self.rx.processed), 0)

    def test_missing_signature_rejected(self):
        code, _ = self.deliver({"id": "e1", "seq": 1}, sig=False)
        self.assertEqual(code, 401)

    def test_tampered_body_rejected(self):
        b = body({"id": "e1", "amount": 100})
        sig = sign(SECRET, b)
        code, _ = self.rx.handle(body({"id": "e1", "amount": 99999}), sig)
        self.assertEqual(code, 401)

    def test_out_of_order_flagged_but_processed(self):
        self.deliver({"id": "e1", "seq": 5})
        code, rec = self.deliver({"id": "e2", "seq": 3})
        self.assertEqual(code, 200)
        self.assertTrue(rec["out_of_order"])
        self.assertTrue(rec["processed"])

    def test_report_counts(self):
        self.deliver({"id": "e1", "seq": 1})
        self.deliver({"id": "e1", "seq": 1})                    # duplicate
        self.deliver({"id": "e2", "seq": 2}, secret="bad")      # bad sig
        report = self.rx.report()
        self.assertEqual(report["received"], 3)
        self.assertEqual(report["processed"], 1)
        self.assertEqual(report["duplicates"], 1)
        self.assertEqual(report["bad_signatures"], 1)


if __name__ == "__main__":
    unittest.main()
