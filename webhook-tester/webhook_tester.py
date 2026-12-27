#!/usr/bin/env python3
"""Webhook 测试框架（Python 3 标准库，零依赖）。

本地启动 HTTP 服务器接收 webhook，逐事件验证：
1. 签名：HMAC-SHA256，请求头 X-Signature: sha256=<hex>，对原始请求体计算，
   用 hmac.compare_digest 防时序攻击。
2. 幂等去重：事件 id（JSON 的 id 字段或 X-Event-Id 头）重复到达时标记 duplicate，
   只处理一次（模拟真实消费者的幂等处理）。
3. 事件顺序：事件带 seq 序号时检测乱序（seq 小于已见最大 seq 标记 out_of_order）。

用法：
  python3 webhook_tester.py --port 8790 --secret mysecret   # 启动接收端
  python3 webhook_tester.py --selftest                      # 自测：模拟重复/乱序/坏签名
"""
import argparse
import hashlib
import hmac
import json
import sys
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def sign(secret, body_bytes):
    return "sha256=" + hmac.new(secret.encode(), body_bytes, hashlib.sha256).hexdigest()


class WebhookReceiver:
    """可独立测试的接收逻辑（不依赖 HTTP 层）。"""

    MAX_SEEN = 10000  # bound idempotency store growth

    def __init__(self, secret):
        if not secret:
            raise ValueError("secret must be non-empty")
        self.secret = secret
        self._lock = threading.Lock()
        self.seen_ids = set()
        self.max_seq = None
        self.events = []       # 每条到达事件的判定记录
        self.processed = []    # 真正被"处理"的事件（通过签名且非重复）

    def handle(self, body_bytes, signature_header, event_id_header=None):
        with self._lock:  # ThreadingHTTPServer: serialize dedupe/seq state
            return self._handle_locked(body_bytes, signature_header, event_id_header)

    def _handle_locked(self, body_bytes, signature_header, event_id_header=None):
        record = {"signature_ok": False, "duplicate": False,
                  "out_of_order": False, "processed": False}
        expected = sign(self.secret, body_bytes)
        record["signature_ok"] = bool(signature_header) and hmac.compare_digest(
            signature_header.strip().encode("utf-8", "replace"), expected.encode())
        try:
            payload = json.loads(body_bytes.decode("utf-8"))
            if not isinstance(payload, dict):
                payload = {}
                record["error"] = "JSON body is not an object"
        except (ValueError, UnicodeDecodeError):
            payload = {}
            record["error"] = "invalid JSON body"
        event_id = payload.get("id") or event_id_header
        if event_id is not None and not isinstance(event_id, (str, int)):
            event_id = str(event_id)  # unhashable ids must not crash dedupe
        seq = payload.get("seq")
        if isinstance(seq, bool) or not isinstance(seq, (int, float)):
            seq = None  # non-numeric seq ignored instead of crashing comparison
        record.update({"id": event_id, "type": payload.get("type"), "seq": seq})

        if not record["signature_ok"]:
            record["verdict"] = "rejected: bad signature"
            self.events.append(record)
            return 401, record
        if event_id is not None and event_id in self.seen_ids:
            record["duplicate"] = True
            record["verdict"] = "duplicate: acknowledged, not reprocessed"
            self.events.append(record)
            return 200, record
        if seq is not None and self.max_seq is not None and seq < self.max_seq:
            record["out_of_order"] = True
        if event_id is not None:
            if len(self.seen_ids) >= self.MAX_SEEN:
                self.seen_ids.clear()  # crude bound; documented limitation
            self.seen_ids.add(event_id)
        if seq is not None:
            self.max_seq = seq if self.max_seq is None else max(self.max_seq, seq)
        record["processed"] = True
        record["verdict"] = "processed" + (" (out of order)" if record["out_of_order"] else "")
        self.processed.append(payload)
        self.events.append(record)
        return 200, record

    def report(self):
        return {
            "received": len(self.events),
            "processed": len(self.processed),
            "duplicates": sum(1 for e in self.events if e["duplicate"]),
            "bad_signatures": sum(1 for e in self.events if not e["signature_ok"]),
            "out_of_order": sum(1 for e in self.events if e["out_of_order"]),
            "events": self.events,
        }


def make_handler(receiver):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            try:
                length = int(self.headers.get("Content-Length", 0))
            except ValueError:
                length = -1
            if length < 0 or length > 1024 * 1024:  # 1 MiB cap (memory DoS guard)
                self.send_response(413); self.end_headers(); return
            body = self.rfile.read(length)
            code, record = receiver.handle(
                body, self.headers.get("X-Signature"), self.headers.get("X-Event-Id"))
            data = json.dumps(record).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/report":
                data = json.dumps(receiver.report(), ensure_ascii=False, indent=2).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            else:
                self.send_response(404)
                self.end_headers()
    return Handler


def serve(port, secret):
    receiver = WebhookReceiver(secret)
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(receiver))
    print(f"webhook receiver on http://127.0.0.1:{server.server_address[1]}/"
          f"  (GET /report 查看报告，Ctrl+C 停止)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    print(json.dumps(receiver.report(), ensure_ascii=False, indent=2))


def send(url, secret, payload, bad_signature=False):
    body = json.dumps(payload).encode()
    sig = sign("wrong-secret" if bad_signature else secret, body)
    req = urllib.request.Request(url, data=body, method="POST", headers={
        "Content-Type": "application/json", "X-Signature": sig})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def selftest():
    secret = "selftest-secret"
    receiver = WebhookReceiver(secret)
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(receiver))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_address[1]}/webhook"
    print(f"selftest receiver: {url}\n")

    cases = [
        ("正常事件 seq=1", {"id": "evt_1", "type": "payment.succeeded", "seq": 1}, False),
        ("正常事件 seq=2", {"id": "evt_2", "type": "payment.succeeded", "seq": 2}, False),
        ("重复投递 evt_2（幂等）", {"id": "evt_2", "type": "payment.succeeded", "seq": 2}, False),
        ("乱序事件 seq=1 晚到", {"id": "evt_3", "type": "payment.refunded", "seq": 1}, False),
        ("坏签名事件", {"id": "evt_4", "type": "payment.succeeded", "seq": 3}, True),
        ("无签名事件", None, False),
    ]
    for label, payload, bad in cases:
        if payload is None:
            body = json.dumps({"id": "evt_5", "type": "ping", "seq": 4}).encode()
            req = urllib.request.Request(url, data=body, method="POST",
                                         headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=5) as resp:
                    code, rec = resp.status, json.loads(resp.read())
            except urllib.error.HTTPError as e:
                code, rec = e.code, json.loads(e.read())
        else:
            code, rec = send(url, secret, payload, bad_signature=bad)
        print(f"{label}: HTTP {code} -> {rec['verdict']}")

    report = receiver.report()
    print("\n--- report ---")
    print(json.dumps({k: v for k, v in report.items() if k != "events"},
                     ensure_ascii=False, indent=2))
    server.shutdown()
    ok = (report["received"] == 6 and report["processed"] == 3
          and report["duplicates"] == 1 and report["bad_signatures"] == 2
          and report["out_of_order"] == 1)
    print("\nSELFTEST", "PASSED" if ok else "FAILED")
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="Webhook 测试框架")
    ap.add_argument("--port", type=int, default=8790)
    ap.add_argument("--secret", default="dev-secret", help="HMAC 签名密钥")
    ap.add_argument("--selftest", action="store_true", help="模拟重复/乱序/坏签名事件自测")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    serve(args.port, args.secret)
    return 0


if __name__ == "__main__":
    sys.exit(main())
