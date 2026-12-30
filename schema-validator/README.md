# JSON Schema Validator (stdlib-only)

Validate JSON data against a JSON Schema subset. No dependencies, Python 3.8+.
Errors carry field paths (`$.owner.email`, `$.tags[2]`) and the violated rule.

Supported (2020-12 subset): `type` (incl. unions; `1.0` is an integer),
`enum`/`const` (deep equality, `true != 1`), `required`, `properties`,
`patternProperties`, `additionalProperties`, `propertyNames`,
`dependentRequired`, `dependentSchemas` (legacy `dependencies` too),
`items` (2020-12 semantics) + `prefixItems`, `contains`/`minContains`/
`maxContains`, `unevaluatedProperties`/`unevaluatedItems`,
`min/maxItems`, `uniqueItems`, `minimum/maximum`,
`exclusiveMinimum/Maximum`, `multipleOf`, `min/maxLength`, `pattern`,
`min/maxProperties`, `allOf/anyOf/oneOf/not`, `if/then/else`,
`$ref` with full base-URI scoping (nested `$id`, `$anchor`, JSON Pointer,
legacy `id`), `$dynamicRef`/`$dynamicAnchor` dynamic scope, and an
optional external-schema registry (`validate(data, schema, {uri: schema})`).
Patterns use ECMA-262 semantics (ASCII `\d`/`\w`, `\p{...}` properties).
`format` is asserted strictly (real calendar dates, etc.): date, time,
date-time, duration, email, idn-email, hostname, idn-hostname, ipv4, ipv6,
uri, uri-reference, iri, iri-reference, uuid, regex, json-pointer,
relative-json-pointer, uri-template. Unknown formats and unsupported
keywords are reported as errors, never silently skipped.
Official JSON-Schema-Test-Suite (2020-12 groups, incl. optional):
2306/2333 = 98.84% — see `../benchmarks/correctness/`. Remaining
failures are mostly the deliberate format-as-assertion deviation.

## Usage
```bash
python3 schema_validator.py demo-schema.json demo-data.json
# INVALID: 5 error(s)
#   $.id: 'not-a-uuid' does not match pattern ... [pattern]
#   $.budgetUsdc: -5 < minimum 0 [minimum]
#   ...
```
Exit code 0 = valid, 1 = invalid, 2 = usage error.
As a library: `from schema_validator import validate; errors = validate(data, schema)`.

## Tests
```bash
python3 -m unittest discover -v   # 30 tests
```
