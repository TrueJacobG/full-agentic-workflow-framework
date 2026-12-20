# PostgreSQL

Prefer `timestamptz` for instants. Preserve date-only values as dates. Keep exact numerics out of lossy conversions. Use identity columns for new integer keys when compatible. On busy tables consider [concurrent index creation](https://www.postgresql.org/docs/current/sql-createindex.html) in a separately reviewed migration. Verify the runner can execute it outside a transaction block and check for an invalid index after interruption.
