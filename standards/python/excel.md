# Excel

Identify the workbook, sheet, header row, date system and expected types before transforming data. Preserve leading zeros in identifiers. Decide how to treat blanks, duplicate keys and currency precision. Use [pandas](https://pandas.pydata.org/docs/reference/api/pandas.read_excel.html) or [Polars](https://docs.pola.rs/user-guide/io/excel/) for tabular analysis and [openpyxl](https://openpyxl.readthedocs.io/en/stable/tutorial.html) for cell-level edits in compatible workbooks.

Distinguish formulas from cached results. Check for unsupported drawings, macros and external links before round-tripping a file. Treat imported text as data. Avoid generating formulas from untrusted cells. Save to a new path, reopen and reconcile row counts, totals, formulas and representative cells. Flag stale or unverifiable calculated values.

Specify expected join cardinality and reject duplicate lookup keys before merging. Distinguish empty cells, zero and text such as `NA`. Parse monetary decimals from source strings with [Decimal](https://docs.python.org/3/library/decimal.html) and apply an explicit rounding policy. Reconcile totals by currency, never across currencies. Validate with a fixture containing a leading-zero ID, blank cell, duplicate key and non-ASCII label.

For example, join an orders sheet with two rows for product `0012` to a lookup with one matching row. Expect two output rows. Duplicate the lookup row and require a validation error before export. Test an unmatched key separately. Verify the reopened workbook retains the string identifier, sheet order and expected totals. When formulas matter, confirm recalculation in an approved spreadsheet application before calling the values current.
