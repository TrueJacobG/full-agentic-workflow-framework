# Vitest

Use the repository's [Vitest](https://vitest.dev/guide/) project and environment. Reset mocks and restore timers per test. Run the affected suite once outside watch mode.

Use the package runner in run mode, for example `pnpm exec vitest run src/cart.test.ts` in a pnpm package with Vitest installed. Run the file alone and with related tests to expose shared mock or module state. Avoid mocking the behavior under test.
