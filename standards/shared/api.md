# API

Validate request shapes and authorize every resource access. Explicitly select response fields. Preserve published envelopes. Consider [Problem Details](https://www.rfc-editor.org/rfc/rfc9457.html) for new APIs. Test unauthorized access, duplicate requests and pagination boundaries. Keep diagnostics free of credentials and personal data.

For new public routes prefer an explicit version and bounded request sizes. Verify resource ownership in the service. Require idempotency for retryable creates where duplicates would cause harm. Test retries with the same key and a changed payload. Use bounded keyset pagination with a unique tiebreaker. Route responses through explicit DTOs. Avoid personal information in URLs. Limit logs to approved identifiers and safe diagnostic fields.
