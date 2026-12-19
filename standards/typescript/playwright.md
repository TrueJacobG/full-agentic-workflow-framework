# Playwright

Follow [test isolation](https://playwright.dev/docs/best-practices) with a fresh context and dedicated test account where authorized. Use stable locators and retrying assertions. Keep traces with sensitive browser data out of shared artifacts.

Use one browser context per actor when testing ownership. Open a shared link as its creator and as a separate user without access. Check both rendered state and the denied operation. Run the affected project and spec, then repeat with the supported narrow viewport. Avoid reusing a personal browser profile.
