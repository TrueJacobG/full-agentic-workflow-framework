# Biome

Respect the workspace's [Biome](https://biomejs.dev/guides/getting-started/), [ESLint](https://eslint.org/docs/latest/use/configure/) and [Prettier](https://prettier.io/docs/configuration) ownership boundaries. Apply the configured formatter to touched paths and inspect the resulting diff. Address diagnostics at their cause. Avoid broad suppressions and incidental file churn.

Run the package check script on the edited paths. Inspect diagnostics separately from formatting differences. For a generated file, change the generator or its approved configuration and regenerate through the repository script.
