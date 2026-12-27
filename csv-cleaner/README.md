# CSV Data Cleaner
Cleans product/tabular CSVs: trims whitespace, dedupes by key column, normalizes prices, flags missing fields and invalid prices with row numbers.
## Usage
python3 csv_cleaner.py demo_input.csv -o cleaned.csv -r report.json --key SKU --price-col price
## Test
python3 test_csv_cleaner.py
Zero dependencies (Python 3 stdlib).
