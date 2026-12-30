# Schema Validator 补强记录（2026-12-29 自主训练）

模拟/训练成果，非真实交付。只改本地代码，未发布、未推送 GitHub。

## 官方测试集通过率（实跑，同口径对比）

- 测试集：json-schema-org/JSON-Schema-Test-Suite commit `5010d02`，
  `validation/tests/` 全量（含 optional），按 2020-12 适用组过滤。
- **运行器修正**：此前 compatibility 误读为并集（`6,<=7` 被当成
  draft6+），实际逗号是区间约束。修正后分母 2667 → 2333；
  旧版 validator 在新口径下重跑基线为 **2011/2333 = 86.20%**
  （此前 83.16% 是错误口径，不再引用）。
- 补强后：**2306/2333 = 98.84%**。运行器同时改为
  `parse_float=Decimal` 并传 `externalSchemas` 注册表。
- 剩余 27 例失败：17 例 format-annotation + 1 例 unknown-format
  （本工具刻意把 format 当断言、未知 format 报错，与规范默认
  annotation 的偏离，README 已声明）；2 vocabulary、2 cross-draft、
  4 non-schemas（optional）、1 idn-hostname。

## 改了什么

1. **$ref 架构重构**：资源索引（绝对 URI → schema）、每节点 base URI、
   $anchor/$dynamicAnchor 按资源索引、legacy `id`、externalSchemas
   注册表；$ref 不再与兄弟关键字合并；schema 感知索引（enum/const/
   未知关键字内的数据不注册 $id/$anchor）。
2. **$dynamicRef/$dynamicAnchor** 动态作用域（最外层作用域胜出、
   指针 ref 跳入嵌套资源根时不注册外层资源等细节）。
3. **ECMA-262 正则翻译**：ASCII \d/\w、ECMA \s、`.` 排除全部行终止符、
   `$` 仅文末、\cX、\p{...} Unicode 属性、(?<name>)/\k<name>、
   空字符类；拒绝 Python 专有语法。pattern/patternProperties/format:regex 共用。
4. **format 补强**：hostname/idn-hostname（A-label 解码回 U-label 校验、
   CONTEXTJ 上下文规则、UTS-46 映射、基础 bidi）、email 引号本地部分、
   uri-template 字面量、URI/IRI authority 与括号规则、闰秒仅 23:59:60 UTC、
   duration 语法、日期时间 ASCII 数字、ipv6 zone id 拒绝。
5. **数值精确性**：Decimal 解析、multipleOf 用 Fraction 精确判定
   （1e308 级不溢出不误判）、unevaluated* 分支作用域隔离。

## 测试实跑

- schema-validator：30/30 通过（新增 4 个回归用例）。
- 五工具综合回归：全部 OK。
- 结构化输出模拟数据集 100 样本：标签与本 validator 一致，
  独立 jsonschema 包交叉核对 95/95 一致（5 例 format 跳过，
  因其默认 annotation 语义），见
  `training/moltjobs/structured-output-dataset-2026-12-29/`。

## 还剩什么 / 没验什么

- vocabulary 自定义 metaschema、cross-draft 历史语义、完整 IDNA
  bidi/Joining_Type 表未做；GitHub 同步仍待 gh 登录。
- 没验：真实客户 schema、pytest 环境、性能、远程 $ref 网络抓取
  （只支持注册表/内嵌资源，不联网）。
