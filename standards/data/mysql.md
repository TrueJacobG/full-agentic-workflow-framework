# MySQL

Verify the deployed engine, server version, SQL mode, collation and time zone before treating local results as representative. Check whether a change needs a table copy or write lock. Separate schema changes from backfills when [implicit commits](https://dev.mysql.com/doc/refman/8.4/en/implicit-commit.html) affect recovery. Test Unicode comparison and case sensitivity for unique keys.

Test a unique key with case variants and accented characters under the actual collation. Compare the query plan on representative local rows before and after an index change. Review the migration's impact on concurrent writes.
