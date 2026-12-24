# Testing

Agree on observable behavior first. Capture a regression with a failing test, verify the failure, then make the smallest working change. Cover success, boundaries and failure with independent expected values. Supply fixed times and deterministic inputs. Use real collaborators where cheap and fake external I/O at its boundary.

Aim for at least 85% coverage of changed logic. Check untested branches by risk. ff-check shows which changed lines no test runs. Run the affected tests, formatter, linter and type checks through repository scripts. Report unverified behavior and skipped checks. Avoid assertions on private helpers or framework internals.

For a retryable write, simulate a lost response after persistence. Assert a second attempt leaves one durable result. For a rejected operation check both the error and the absence of side effects. Run individual cases independently to expose ordering dependencies.
