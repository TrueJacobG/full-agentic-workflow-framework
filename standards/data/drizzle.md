# Drizzle

Keep the schema, migration history and deployed shape aligned. Use the project's [migration workflow](https://orm.drizzle.team/docs/migrations) and inspect generated SQL for accidental drops and inferred renames. Require explicit delete semantics. Validate JSON columns on read. Preserve numeric precision when mapping rows into application types.

Keep insert and select types separate. Map rows to an explicit response shape. For a new relationship check the generated constraint, supporting index and deletion policy. Test a missing parent and a duplicate insert against a disposable local database.
