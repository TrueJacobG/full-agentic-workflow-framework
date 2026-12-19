# Rust

Prefer the standard library for small tools. Return [Result](https://doc.rust-lang.org/book/ch09-02-recoverable-errors-with-result.html) for recoverable failures. Avoid unchecked unwraps on input and unnecessary allocation. Use the existing Cargo toolchain, rustfmt, Clippy and focused tests. Benchmark before optimizing.

Borrow `&str` and slices where ownership stays with the caller. Parse once into a domain type. Propagate failures with `?` and match typed error variants in tests. Avoid `unwrap` and `expect` in production. Keep binary diagnostics on stderr.

For a small converter, test empty input, an invalid record and a valid record with `cargo test`. Check command behavior on a synthetic fixture with `cargo run --` and the required arguments. Run `cargo fmt --check` and `cargo clippy --all-targets -- -D warnings` where compatible.
