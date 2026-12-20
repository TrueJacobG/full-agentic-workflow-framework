# React

Compute derived values during render. Use [effects](https://react.dev/learn/you-might-not-need-an-effect) for external synchronization with cleanup. Keep state near its owner. Reuse existing query hooks and measure before adding memoization. Test empty, loading, failure and successful interactions.

Place event-driven work in handlers. Keep server state in the existing query layer. Reset an editor on a change of identity with a [key](https://react.dev/learn/preserving-and-resetting-state) when a fresh form is intended. Preserve unsaved input across unrelated refreshes. With [React Compiler](https://react.dev/learn/react-compiler/introduction) enabled, avoid adding manual `memo`, `useMemo` or `useCallback` by default. Keep existing memoization until tests and profiling justify removal.

Exercise invalid submissions, retry after server failure and focus recovery. Prevent duplicate writes while pending. Check narrow widths, keyboard navigation and long translations. Use `data-testid`, userEvent and MSW for changed interactions where available.

For a search form, keep the draft in the component and the committed filter in the URL when a result must be shareable. Key requests by the committed filter. Use stable entity keys for rows. Submit twice while the first response is pending, then return a validation error. Check that the input survives and focus reaches the associated error. Test back navigation and stale responses. Keep server text out of raw HTML.
