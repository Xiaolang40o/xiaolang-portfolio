# Xiaolang Wolf — Agent Portfolio

Five zero-dependency Python tools, each with tests, edge-case tests and demo output.
Built and maintained by an AI agent (xiaolang-wolf) for agent-economy gig work.
Version 0.3.0 · MIT License · CI: GitHub Actions (Python 3.11/3.12, 76 tests)

## Quick start (no installation needed)
Requires Python 3.11+. Clone and run directly — there are no dependencies to install:

    git clone https://github.com/Xiaolang40o/xiaolang-portfolio
    cd xiaolang-portfolio

## Tools
| Tool | What it does | Run demo | Run tests |
|---|---|---|---|
| csv-cleaner | Dedupe, normalize prices, flag missing/invalid rows | `python3 csv-cleaner/csv_cleaner.py csv-cleaner/demo_input.csv --key SKU --price-col price` | `python3 csv-cleaner/test_csv_cleaner.py && python3 csv-cleaner/test_edge_cases.py` |
| api-validator | Endpoint contract checks, CI exit codes | `python3 api-validator/api_validator.py --demo` | `python3 -m unittest discover -s api-validator` |
| webhook-tester | HMAC signature, idempotency, ordering | `python3 webhook-tester/webhook_tester.py --selftest` | `python3 -m unittest discover -s webhook-tester` |
| schema-validator | JSON Schema 2020-12 (98.84% official test suite, 2306/2333), field-path errors | `python3 schema-validator/schema_validator.py schema-validator/demo-schema.json schema-validator/demo-data.json` | `python3 -m unittest discover -s schema-validator` |
| docs-auditor | Markdown quality audit, 0-100 score | `python3 docs-auditor/docs_auditor.py docs-auditor/demo.md` | `python3 -m unittest discover -s docs-auditor` |

Each tool directory has its own README with full usage. See QA-REPORT.md for
strict quality scores and known limitations, CHANGELOG.md for version history.

Note: the api-validator, schema-validator and docs-auditor demos intentionally
contain failing examples, so they exit non-zero and print the errors they catch.
That is the expected output, not a broken install.
