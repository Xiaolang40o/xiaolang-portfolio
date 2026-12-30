# Changelog
## v0.3.0 — 2026-12-30
- schema-validator: patternProperties/prefixItems/contains/if-then/unevaluated*, $ref base-URI scoping, $dynamicRef/$dynamicAnchor, ECMA-262 pattern semantics, strict format assertion, exact Decimal numerics. Official JSON-Schema-Test-Suite (2020-12, incl. optional): 2306/2333 = 98.84%; remaining failures mostly the deliberate format-as-assertion deviation. Local tests 30/30; portfolio total 76 tests.
- benchmarks/correctness: reproducible suite runner and dated reports.
## v0.2.0 — 2026-12-27
- QA hardening: 34 edge-case tests added (61 total), security fixes
  (SSRF/file:// block, body size caps, CSV formula injection, ReDoS/recursion guards).
- GitHub Actions CI (Python 3.11/3.12), QA-REPORT.md, QA-LOG.md.
- MIT LICENSE, unified README.
## v0.1.0 — 2026-12-27
- Initial release: csv-cleaner, api-validator, webhook-tester,
  schema-validator, docs-auditor. Zero third-party dependencies.
