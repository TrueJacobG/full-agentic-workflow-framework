# Zod

Parse external inputs once with [schemas](https://zod.dev/basics). Infer types from validated values and handle failed parsing explicitly. Reject unexpected write fields where the contract permits. Redact raw payloads from error messages.

Use branded identifiers when two valid strings could be accidentally swapped. Distinguish schema input from output when transformations apply. Restrict coercion to known representations. For example, test a literal false string before accepting a boolean query flag. Put shared wire schemas next to their consumers' contract tests.

Exercise omitted fields, explicit null, an extra field and an invalid discriminant. For a transformed schema check both the accepted wire shape and the normalized value. Keep parse failures out of downstream repositories.
