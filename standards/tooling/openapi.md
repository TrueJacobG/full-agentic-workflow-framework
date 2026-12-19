# OpenAPI

For an existing [OpenAPI](https://spec.openapis.org/oas/latest.html) contract verify operation IDs, auth requirements, accepted content types, required fields and status-specific response schemas. Preserve missing vs nullable fields. Use the repository generator and inspect the contract diff. Check a previous consumer against the new schema before releasing a shared change.

For a new optional field, run an existing client against a response containing the field and the updated client against an older response without it. Include a documented error response and verify the generator introduces no unrelated changes.
