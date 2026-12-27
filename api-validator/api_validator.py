#!/usr/bin/env python3
"""API 自动化验证工具（Python 3 标准库，零依赖）。

读取 JSON 配置的端点列表，逐个请求并校验：
- 期望状态码 expect_status
- 期望 JSON 字段 expect_fields：{点路径: 期望值}，支持嵌套如 "data.user.id"
- 必填字段 require_fields：[点路径]，只校验存在且非 null
- 最大响应时间 max_ms（可选）

用法：
  python3 api_validator.py config.json [--json report.json]
  python3 api_validator.py --demo          # 本地 mock 服务器演示，不依赖外网

退出码：全部通过 0；有失败 1；配置错误 2。
"""
import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading


def get_path(obj, path):
    """按点路径取值；数字段落按列表下标。返回 (found, value)。"""
    cur = obj
    for part in path.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        elif isinstance(cur, list) and part.isdigit() and int(part) < len(cur):
            cur = cur[int(part)]
        else:
            return False, None
    return True, cur


MAX_BODY = 5 * 1024 * 1024  # cap response size (memory DoS guard)

def _strict_eq(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    return a == b

def check_endpoint(ep, timeout=10):
    """请求单个端点并校验，返回结果 dict。"""
    if not isinstance(ep, dict) or not ep.get("url"):
        return {"name": "?", "method": "?", "url": None, "elapsed_ms": 0, "ok": False,
                "checks": [{"check": "config", "ok": False,
                            "detail": "endpoint must be an object with a url"}]}
    scheme = urllib.parse.urlparse(str(ep["url"])).scheme.lower()
    if scheme not in ("http", "https"):
        return {"name": ep.get("name", ep["url"]), "method": "?", "url": ep["url"],
                "elapsed_ms": 0, "ok": False,
                "checks": [{"check": "config", "ok": False,
                            "detail": f"refused non-http(s) URL scheme {scheme!r} (SSRF/local-file guard)"}]}
    name = ep.get("name", ep.get("url", "?"))
    method = ep.get("method", "GET").upper()
    url = ep["url"]
    headers = dict(ep.get("headers", {}))
    body = None
    if "body" in ep:
        body = json.dumps(ep["body"]).encode()
        headers.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=body, method=method, headers=headers)
    result = {"name": name, "method": method, "url": url, "checks": []}
    start = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status, raw = resp.status, resp.read(MAX_BODY + 1)
    except urllib.error.HTTPError as e:
        status, raw = e.code, e.read(MAX_BODY + 1)
    except Exception as e:  # 网络错误也记为失败，不崩溃
        result["elapsed_ms"] = round((time.time() - start) * 1000)
        result["checks"].append({"check": "request", "ok": False, "detail": f"{type(e).__name__}: {e}"})
        result["ok"] = False
        return result
    result["elapsed_ms"] = round((time.time() - start) * 1000)
    result["status"] = status
    if len(raw) > MAX_BODY:
        result["checks"].append({"check": "body_size", "ok": False,
                                 "detail": f"response exceeds {MAX_BODY} bytes cap"})
        raw = raw[:MAX_BODY]

    expect_status = ep.get("expect_status", 200)
    result["checks"].append({
        "check": "status", "ok": status == expect_status,
        "detail": f"got {status}, expect {expect_status}"})

    payload = None
    if ep.get("expect_fields") or ep.get("require_fields"):
        try:
            payload = json.loads(raw.decode("utf-8", "replace"))
        except json.JSONDecodeError:
            result["checks"].append({"check": "json_parse", "ok": False,
                                     "detail": "response body is not valid JSON"})
    for path, expected in (ep.get("expect_fields") or {}).items():
        found, value = get_path(payload, path) if payload is not None else (False, None)
        result["checks"].append({
            "check": f"field {path}", "ok": found and _strict_eq(value, expected),
            "detail": f"got {value!r}, expect {expected!r}" if found else "field missing"})
    for path in ep.get("require_fields") or []:
        found, value = get_path(payload, path) if payload is not None else (False, None)
        result["checks"].append({
            "check": f"require {path}", "ok": found and value is not None,
            "detail": "present" if found and value is not None else "missing or null"})
    if ep.get("max_ms") is not None:
        result["checks"].append({
            "check": "latency", "ok": result["elapsed_ms"] <= ep["max_ms"],
            "detail": f"{result['elapsed_ms']}ms <= {ep['max_ms']}ms"})
    result["ok"] = all(c["ok"] for c in result["checks"])
    return result


def run_config(config, timeout=10):
    endpoints = config.get("endpoints", []) if isinstance(config, dict) else []
    if not isinstance(endpoints, list):
        endpoints = []
    results = [check_endpoint(ep, timeout=timeout) for ep in endpoints]
    return {"total": len(results),
            "passed": sum(1 for r in results if r["ok"]),
            "failed": sum(1 for r in results if not r["ok"]),
            "results": results}


def print_report(report):
    for r in report["results"]:
        mark = "PASS" if r["ok"] else "FAIL"
        print(f"[{mark}] {r['method']} {r['name']} ({r.get('elapsed_ms', '?')}ms)")
        for c in r["checks"]:
            if not c["ok"]:
                print(f"       x {c['check']}: {c['detail']}")
    print(f"\n{report['passed']}/{report['total']} endpoints passed"
          + (f", {report['failed']} failed" if report["failed"] else ""))


# ---------- demo mock 服务器 ----------
class _MockHandler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/health":
            self._send(200, {"status": "ok", "version": "1.2.0"})
        elif self.path == "/users/1":
            self._send(200, {"data": {"user": {"id": 1, "name": "xiaolang", "roles": ["agent"]}}})
        elif self.path == "/broken":
            self._send(200, {"status": "degraded"})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        length = min(max(int(self.headers.get("Content-Length", 0) or 0), 0), MAX_BODY)
        body = json.loads(self.rfile.read(length) or b"{}")
        if self.path == "/echo":
            self._send(201, {"received": body, "ok": True})
        else:
            self._send(404, {"error": "not found"})


def demo_config(base):
    return {"endpoints": [
        {"name": "health", "url": f"{base}/health", "expect_status": 200,
         "expect_fields": {"status": "ok"}, "require_fields": ["version"], "max_ms": 2000},
        {"name": "user detail", "url": f"{base}/users/1",
         "expect_fields": {"data.user.id": 1, "data.user.roles.0": "agent"}},
        {"name": "create echo", "method": "POST", "url": f"{base}/echo",
         "body": {"hello": "world"}, "expect_status": 201,
         "expect_fields": {"received.hello": "world", "ok": True}},
        {"name": "missing route is 404", "url": f"{base}/nope", "expect_status": 404,
         "expect_fields": {"error": "not found"}},
        {"name": "intentional failure demo", "url": f"{base}/broken",
         "expect_fields": {"status": "ok"}},
    ]}


def main(argv=None):
    ap = argparse.ArgumentParser(description="API 自动化验证工具")
    ap.add_argument("config", nargs="?", help="JSON 配置文件路径")
    ap.add_argument("--demo", action="store_true", help="本地 mock 演示（不依赖外网）")
    ap.add_argument("--json", dest="json_out", help="把报告写入 JSON 文件")
    ap.add_argument("--timeout", type=float, default=10)
    args = ap.parse_args(argv)

    if args.demo:
        server = ThreadingHTTPServer(("127.0.0.1", 0), _MockHandler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_address[1]}"
        print(f"demo mock server: {base}\n")
        config = demo_config(base)
    elif args.config:
        try:
            with open(args.config, encoding="utf-8") as f:
                config = json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            print(f"config error: {e}", file=sys.stderr)
            return 2
    else:
        ap.print_usage(sys.stderr)
        return 2

    report = run_config(config, timeout=args.timeout)
    print_report(report)
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
    if args.demo:
        server.shutdown()
    return 0 if report["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
