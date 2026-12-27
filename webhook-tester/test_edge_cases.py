import json, threading, unittest
from webhook_tester import WebhookReceiver, sign
class Edge(unittest.TestCase):
    def setUp(self): self.r=WebhookReceiver("s3cret")
    def send(self,payload,secret="s3cret",sig=None):
        body=payload if isinstance(payload,bytes) else json.dumps(payload).encode()
        return self.r.handle(body, sig if sig is not None else sign(secret,body))
    def test_non_dict_payload_no_crash(self):
        code,rec=self.send(b"[1,2,3]"); self.assertEqual(code,200); self.assertIn("error",rec)
    def test_invalid_json_and_empty_body(self):
        self.assertEqual(self.send(b"not json")[0],200)
        self.assertEqual(self.send(b"")[0],200)
    def test_unhashable_id_and_string_seq(self):
        code,rec=self.send({"id":["x"],"seq":"3"}); self.assertEqual(code,200)
        code,rec=self.send({"id":"a","seq":True}); self.assertEqual(code,200)
    def test_non_ascii_signature_no_crash(self):
        code,rec=self.send({"id":"a"},sig="sha256=ééé"); self.assertEqual(code,401)
    def test_empty_secret_rejected(self):
        with self.assertRaises(ValueError): WebhookReceiver("")
    def test_concurrent_duplicates_processed_once(self):
        body=json.dumps({"id":"evt_x","seq":1}).encode(); sig=sign("s3cret",body)
        threads=[threading.Thread(target=self.r.handle,args=(body,sig)) for _ in range(20)]
        [t.start() for t in threads]; [t.join() for t in threads]
        self.assertEqual(self.r.report()["processed"],1)
        self.assertEqual(self.r.report()["duplicates"],19)
if __name__=="__main__": unittest.main(verbosity=2)
