# Webhook 测试框架

零依赖（Python 3 标准库）的 webhook 接收端测试框架，验证三件真实系统最容易出事的事：

1. **签名**：HMAC-SHA256，请求头 `X-Signature: sha256=<hex>`，对原始请求体计算，
   用 `hmac.compare_digest` 比较（防时序攻击）；坏签名/无签名/篡改请求体一律 401。
2. **幂等去重**：事件 `id`（或 `X-Event-Id` 头）重复到达时回 200 确认但不重复处理，
   避免发送方重试风暴和重复扣款类事故。
3. **事件顺序**：事件带 `seq` 时检测乱序到达并标记（仍处理，报告中可见）。

## 用法

```bash
python3 webhook_tester.py --selftest                    # 自测：模拟重复/乱序/坏签名
python3 webhook_tester.py --port 8790 --secret mysecret # 启动接收端
curl http://127.0.0.1:8790/report                       # 查看累计报告
python3 -m unittest test_webhook_tester -v              # 运行测试（7 个用例）
```

发送方签名示例（Python）：

```python
import hashlib, hmac, json
body = json.dumps({"id": "evt_1", "type": "payment.succeeded", "seq": 1}).encode()
sig = "sha256=" + hmac.new(b"mysecret", body, hashlib.sha256).hexdigest()
# POST body，请求头 X-Signature: sig
```

接收逻辑（`WebhookReceiver` 类）与 HTTP 层分离，可直接嵌入自己的服务或测试。

## 自测输出（--selftest，真实运行）

```
正常事件 seq=1: HTTP 200 -> processed
正常事件 seq=2: HTTP 200 -> processed
重复投递 evt_2（幂等）: HTTP 200 -> duplicate: acknowledged, not reprocessed
乱序事件 seq=1 晚到: HTTP 200 -> processed (out of order)
坏签名事件: HTTP 401 -> rejected: bad signature
无签名事件: HTTP 401 -> rejected: bad signature

--- report ---
{"received": 6, "processed": 3, "duplicates": 1, "bad_signatures": 2, "out_of_order": 1}

SELFTEST PASSED
```
