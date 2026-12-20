# React Native

Use stable list keys, accessible controls, safe areas and `testID` on interaction targets. Keep long lists virtualized. Cover permission denial and offline recovery where relevant. Check [native behavior](https://reactnative.dev/docs/testing-overview) on the supported device or simulator, including keyboard handling and navigation.

Use stable entity IDs. If the project uses [FlashList](https://shopify.github.io/flash-list/docs/fundamentals/performance/), supply item types for mixed rows and verify recycled cells never keep a previous item's selection. Avoid fresh object props in hot render paths. Test rapid scrolling, dynamic text and screen focus restoration.

Prefer [Reanimated](https://docs.swmansion.com/react-native-reanimated/docs/guides/performance/) worklets or supported native-driver animations for frequent updates. Respect reduced motion. Check a release build on a representative low-end device for performance-sensitive changes. Identify simulator-only evidence explicitly.

Request permissions at the point of use and offer recovery after denial. Give controls a role, accessible name and state. Aim for 48 dp touch targets. Test keyboard overlap, safe areas and text scaling. For offline edits, keep a stable operation ID through reconnects. Simulate losing a response after the server accepted a write. Verify reconnect produces one result.
