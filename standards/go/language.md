# Go

Prefer the standard library and the existing module. Return errors with context and close resources promptly. Keep concurrency bounded and propagate cancellation. Run gofmt and focused [Go tests](https://go.dev/doc/tutorial/add-a-test), including invalid input.

For a utility, isolate flag parsing from a function that accepts readers and writers. Pass context first for cancellable I/O. Check errors immediately and wrap with the operation and `%w` when callers need the cause. Return errors from libraries. Keep process exit in main. Give workers a stop condition and wait for them before returning.

Use table-driven subtests for empty input, valid output and a failing writer. Run `go test ./path/to/package -run TestConvert`, check touched files with `gofmt -l` and run the configured linter. Run `go run .` only with safe fixture inputs.
