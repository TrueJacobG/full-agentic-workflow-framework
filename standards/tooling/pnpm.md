# pnpm

Restore from the workspace root with a frozen lockfile. Use [workspace filters](https://pnpm.io/filtering) for focused checks. Include affected consumers of changed shared packages. Treat a lockfile mismatch as a decision point. Preserve toolchain pins and build-script restrictions.

For a workspace package run its actual script, for example `pnpm --filter web test`. Confirm the filter selected the expected package. Run dependent checks after changing exported types. Verify a dependency restore leaves tracked manifests and locks unchanged.
