# CSV Data Cleaner
Zero-dependency Python 3 tool that cleans product/tabular CSVs: trims
whitespace, dedupes by key column, normalizes prices, flags missing fields
and invalid prices (incl. NaN/inf/negative) with row numbers, and escapes
spreadsheet formula injection (cells starting with `= + - @`).
## Install
No install needed: Python 3.8+ standard library only. Clone and run.
## Usage
```bash
python3 csv_cleaner.py demo_input.csv -o cleaned.csv -r report.json --key SKU --price-col price
```
Exit codes: 0 ok, 2 unreadable input or unknown --key/--price-col column.
## Demo output (demo_input.csv, 5 rows)
```json
{"input_rows": 5, "issues": {"duplicate": 1, "missing:name": 1, "invalid_price": 2, "formula_escaped": 1}, "output_rows": 4}
```
## Tests
```bash
python3 test_csv_cleaner.py && python3 -m unittest test_edge_cases -v
```
## Limitations
Loads whole file in memory (no streaming); price column assumes plain
numbers with optional `$`/thousands commas; no date/type inference.
