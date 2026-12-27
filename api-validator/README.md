# API 自动化验证工具

零依赖（Python 3 标准库）的 API 端点验证工具：按 JSON 配置逐个请求端点，
校验状态码、JSON 字段值、必填字段和响应时间，输出通过/失败报告。
适合 API 文档示例验证、部署后冒烟测试、第三方 API 健康检查。

## 用法

```bash
python3 api_validator.py --demo                 # 本地 mock 演示，不依赖外网
python3 api_validator.py config.json            # 按配置验证
python3 api_validator.py config.json --json report.json   # 同时输出 JSON 报告
python3 -m unittest test_api_validator -v       # 运行测试（9 个用例）
```

退出码：全部通过 `0`，有失败 `1`，配置错误 `2`（可直接接 CI）。

## 配置格式

见 `example-config.json`。每个端点支持：
- `name` / `method` / `url` / `headers` / `body`
- `expect_status`：期望状态码（默认 200；期望 404 也算通过）
- `expect_fields`：`{"点路径": 期望值}`，支持嵌套与列表下标，如 `data.user.roles.0`
- `require_fields`：只校验字段存在且非 null
- `max_ms`：响应时间上限

网络错误记为失败而非崩溃，报告会给出具体失败原因。

## 演示输出（--demo，真实运行）

```
demo mock server: http://127.0.0.1:46249

[PASS] GET health (33ms)
[PASS] GET user detail (1ms)
[PASS] POST create echo (1ms)
[PASS] GET missing route is 404 (1ms)
[FAIL] GET intentional failure demo (1ms)
       x field status: got 'degraded', expect 'ok'

4/5 endpoints passed, 1 failed
```

最后一个端点是故意配错期望值，演示失败报告长什么样。
