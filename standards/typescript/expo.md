# Expo

Respect the installed SDK, native module versions and build profile. Use the existing [Jest setup](https://docs.expo.dev/develop/unit-testing/) for component behavior and a compatible development build for native changes. Get approval for native regeneration, builds, distribution and updates.

Use the existing secure storage adapter for sensitive runtime values. Plan recovery if [SecureStore](https://docs.expo.dev/versions/latest/sdk/securestore/) becomes unavailable. Exclude sensitive state from ordinary persisted caches. Verify cold launch, a denied permission and recovery from backgrounding for affected flows. Run the project's approved [Expo Doctor](https://docs.expo.dev/develop/tools/) check after dependency changes.

For Router changes, validate deep link parameters at entry and enforce access through the owning layout. Exercise a cold deep link, signed-out navigation and return after authentication. Verify public build settings contain only public values. Check native runtime compatibility before proposing an over-the-air update. Validate native changes in a compatible development build.
