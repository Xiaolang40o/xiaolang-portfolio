# Portfolio QA Report (2026-12-27, strict audit)
Method: read all source, added edge-case tests per tool, fixed defects found,
re-ran everything (61 tests, all pass; full log in QA-LOG.md). Scores are
against a paid commercial deliverable bar, not a demo bar. No tool reaches 80:
these are solid single-purpose utilities, not products.

## csv-cleaner — 68/100
Done: trim, key dedupe, price normalize, missing/invalid flags with rows,
formula-injection escaping, unknown-column guard (exit 2).
Coverage: 7 tests (demo rows, empty, NaN/inf, formula, missing key, None).
Fixed in audit: NaN/inf prices passed as valid; `--key` typo silently deduped
every row after the first; formula injection unescaped; empty input wrote no
output file; ragged rows could crash DictWriter.
Defects/gap: whole file in memory (no streaming); one price column only; no
date/number type inference; duplicate detection is exact-match only.
Next: streaming mode, multi-column types, fuzzy dedupe option.

## api-validator — 74/100
Done: status/field/require/latency checks, nested+index paths, demo mock,
JSON report, CI exit codes 0/1/2.
Coverage: 15 tests incl. unreachable host, bad config, bool/int strictness.
Fixed: `file://` URLs were fetchable (local-file/SSRF) — now http(s) only;
unbounded response read (memory DoS) — 5 MiB cap; missing url/bad config
crashed with traceback; `True == 1` false-pass on field checks.
Defects/gap: no auth helpers (OAuth/token refresh), no retries, sequential
only, no OpenAPI import; private-IP targets still allowed by design (it is a
tester) — documented, must not be exposed as a public service.
Next: OpenAPI import, parallel runs, retry/backoff, header templating.

## webhook-tester — 72/100
Done: HMAC-SHA256 verify (compare_digest), idempotency dedupe, seq ordering,
report endpoint, selftest.
Coverage: 13 tests incl. 20-thread duplicate race (processed exactly once).
Fixed: non-object JSON payload crashed (`.get` on list); unhashable event id
and string seq crashed; non-ASCII signature crashed compare_digest; invalid/
huge Content-Length (memory DoS) — 1 MiB cap + 413; no lock under
ThreadingHTTPServer (duplicate double-process race); empty secret accepted.
Defects/gap: dedupe store is in-memory and crudely cleared at 10k ids; no
timestamp/replay-window check; /report unauthenticated (localhost bind only);
single secret, no rotation.
Next: replay window, persistent dedupe, multi-secret rotation.

## schema-validator — 70/100
Done: broad JSON Schema subset, local $ref incl. root `#`, field-path errors,
CLI exit codes.
Coverage: 15 tests incl. circular $ref, bad pattern, deep nesting.
Fixed: circular $ref hung/recursed; unresolvable $ref and invalid regex
crashed; root ref `#` rejected; enum `1 == True` false-pass; multipleOf 0
silently ignored; ipv4 accepted 999.x; unsupported keywords (e.g.
patternProperties) were silently ignored giving false VALID — now flagged.
Defects/gap: still a subset (no patternProperties/prefixItems/contains/
if-then/$dynamicRef — flagged, not implemented); format checks are regex-
shallow (date-time accepts month 99); pattern ReDoS possible from untrusted
schema; uniqueItems O(n^2).
Next: implement patternProperties + prefixItems, real date parsing, ReDoS guard.

## docs-auditor — 66/100
Done: broken relative links/images, heading skips, code-lang, img-alt,
TODO leftovers, long lines, trailing ws, 0-100 score.
Coverage: 11 tests incl. inline-code false positives, URL-encoded links.
Fixed: fence info strings (` ```python linenums `) not recognized; links/TODO
inside inline code false-flagged; %20-encoded targets false broken; missing/
binary file crashed with traceback; empty doc scored 96 (now error).
Defects/gap: no reference-style links, setext headings, or anchor existence
checks; external links unchecked; scoring weights are arbitrary; link check
follows ../ outside the doc tree (existence oracle if run on untrusted docs).
Next: reference links + anchor validation, config file, directory mode.

## Repo-level
- Clone-and-run verified from a clean copy: all 5 test suites pass, demos run.
- CI added: .github/workflows/tests.yml (Python 3.11/3.12, all tests + smoke).
- Remaining commercial gap (all tools): no packaging (pip), READMEs uneven in language, no benchmarks. (LICENSE, CHANGELOG and VERSION added in v0.2.0 after this QA pass.)


## Update 2026-12-30 (schema-validator only)
The 2026-12-27 schema section above is superseded: patternProperties,
prefixItems, contains, if/then/else, unevaluated*, $dynamicRef, strict
format and base-URI-scoped $ref are now implemented (see
schema-validator/README.md). Official suite: 2306/2333 = 98.84%
(benchmarks/correctness/schema-validator-2026-12-29.md). Portfolio local
tests: 76, all passing on 2026-12-30. Other tools unchanged since v0.2.0;
their scores above stand. Not verified: real client schemas, performance,
remote $ref fetching (external schemas use an explicit registry).
