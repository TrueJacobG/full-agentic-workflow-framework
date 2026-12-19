# SQL

Use parameterized queries, explicit columns, indexed lookup paths and stable ordering. Review generated SQL for locks and data loss. Add forward migrations and preserve compatibility through deployment. Never edit applied migrations. Test only with approved local databases.

Keep [PostgreSQL transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html) short. Account for [implicit commits in MySQL](https://dev.mysql.com/doc/refman/8.4/en/implicit-commit.html). Verify [SQLite foreign key enforcement](https://sqlite.org/foreignkeys.html) per connection. Follow existing [Drizzle](https://orm.drizzle.team/docs/migrations) or [Prisma](https://www.prisma.io/docs/orm/prisma-migrate) migration conventions. Require approval before changing schemas.

Declare nullability, uniqueness and checks in the database. Give each [foreign key](https://www.postgresql.org/docs/current/ddl-constraints.html) an explicit delete policy and cover referencing columns with an appropriate index. Check existing composite indexes before adding another. Batch related lookups and inspect query plans against representative local data. Keep remote calls outside transactions.

For a live table, add compatible columns, backfill in bounded batches and remove the old representation in a later approved release. Check old and new consumers against the intermediate schema. Review timeout and recovery behavior. A reversible deployment can still leave irreversible data changes.
