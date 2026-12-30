# Schema Validator 补强记录（2026-12-28 晚）

执行：alan 21:33 指示「去补强」后的自主训练。只改本地代码与测试，未发布、未推送 GitHub。

## 官方测试集通过率（前后对比，实跑）

- 测试集：json-schema-org/JSON-Schema-Test-Suite，clone 于 /tmp/jsts，
  commit `5010d02`；跑 `validation/tests/` 全量，按 compatibility 过滤
  2020-12 适用组（含 optional/ 子目录）。
- 运行器：`run_official_suite.py`（同目录，新增）；每例以
  「errors 为空 == 期望 valid」判定，异常计失败，不隐藏。
- 改前：**1499/2667 = 56.21%**（core 不含 optional：1381/2444 = 56.51%）
- 改后：**2218/2667 = 83.16%**（core：2070/2444 = 84.70%）
- 这是官方测试集的实测通过率，不是自评分数；剩余失败集中在
  $id 作用域/legacy id（id.json 21/66、id-legacy 20/92）、$dynamicRef
  （13/48）、idn-hostname/hostname 严格性、ECMA regex 方言、
  uri-template 细节、远程 $ref（需 ref server，本地未起）。

## 改了什么（schema-validator/schema_validator.py）

1. **format 严格校验**（审计最危险项）：date 查真实日历（2026-99-99、
   2026-02-29 均判无效，2024-02-29 有效）；date-time/time 查真实
   日期+时刻+偏移（空格分隔、无偏移判无效，闰秒 60 接受）；
   新增 duration、uuid、ipv6、hostname、idn-hostname、idn-email、
   uri-reference、iri、iri-reference、regex、json-pointer、
   relative-json-pointer、uri-template；uri 放宽到合法非层级 URI
   （urn:isbn:... 有效）；email 按 RFC（a@b 合法、双 @/点开头无效）。
   **未知 format 报 unsupported-format，不再静默放行**（format 在本工具
   为断言语义，与规范默认 annotation 不同，README 已写清）。
2. **新关键字**：patternProperties（与 additionalProperties 联动）、
   dependentRequired、dependentSchemas、propertyNames、contains +
   min/maxContains、prefixItems + items 的 2020-12 语义（旧 tuple 形式
   兼容）、if/then/else、unevaluatedProperties/unevaluatedItems
   （含 allOf/anyOf/oneOf/if 分支的 evaluated 收集）、legacy
   dependencies、exclusiveMinimum/Maximum 布尔旧形式。
3. **等值与类型**：enum/const/uniqueItems 改深 JSON 等值（1==1.0、
   true!=1、嵌套结构）；type integer 接受 1.0；multipleOf 用 Decimal
   精确判定并防 inf 溢出；$ref 支持 $anchor 与内嵌 $id 索引。
4. 测试：新增 test_format_and_keywords.py（11 个用例，含审计探针回归）；
   test_edge_cases.py 的 unsupported 用例从 patternProperties 改为
   $dynamicRef（前者已支持）。README 同步更新。

## 测试实跑

- `python3 -m unittest discover`（schema-validator 目录）：
  **26/26 通过**（原 15 + 新增 11）。环境无 pytest，未验 pytest。

## 还剩什么

- $id 完整作用域解析（相对 ref 随嵌套 base 变化）、$dynamicRef/
  $dynamicAnchor、远程 $ref、ECMA-262 regex 方言转换、
  idn-hostname 的完整 IDNA/bidi 规则、oneOf/anyOf 失败分支原因。
- GitHub 同步仍待 gh 登录（本次未推送，本地与远程已不一致，推送前
  须读回核验）。

## 没验什么

- 远程 $ref 用例（suite 需 ref server，未起，计入失败未隐藏）；
  真实客户 schema 上的表现；pytest 环境；性能。
