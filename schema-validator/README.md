# JSON Schema Validator (stdlib-only)

Validate JSON data against a JSON Schema subset. No dependencies, Python 3.8+.
Errors carry field paths (`$.owner.email`, `$.tags[2]`) and the violated rule.

Supported: `type` (incl. unions), `enum`, `const`, `required`, `properties`,
`additionalProperties`, `items`, `min/maxItems`, `uniqueItems`,
`minimum/maximum`, `exclusiveMinimum/Maximum`, `multipleOf`,
`min/maxLength`, `pattern`, `format` (email/uri/date-time/date/ipv4),
`min/maxProperties`, `allOf/anyOf/oneOf/not`, local `$ref` (`#/$defs/...`).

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
python3 -m unittest test_schema_validator -v   # 6 tests
```
