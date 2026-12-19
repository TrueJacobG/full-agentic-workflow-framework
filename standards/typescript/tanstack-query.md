# TanStack Query

Include all inputs that change a result in the [query key](https://tanstack.com/query/latest/docs/framework/react/guides/query-keys). Invalidate affected data after writes and verify recovery from optimistic update failure.

Use a key factory per domain. Include tenant, sort and pagination where relevant. Set freshness based on acceptable staleness. On mutation failure restore the previous visible state and reconcile with the server. Test a filter change during an in-flight request and verify the old result stays under its own key.
