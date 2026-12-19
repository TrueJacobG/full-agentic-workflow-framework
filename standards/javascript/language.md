# JavaScript

Prefer small pure functions and factories. Match the package's [module system](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Modules). Keep shared arrays immutable and avoid hidden module state. Await async work or return the promise. Test rejection and partial failure. Validate data at each entry point. Keep configuration out of business functions.

For new Node services prefer ESM and the `node:` prefix. Validate startup settings once and inject the resulting configuration. Keep imports free of listeners, timers and connections. Close owned resources after tests and on shutdown. Bound parallel calls, propagate cancellation where supported and exercise a partial failure.

For a batch operation, decide whether one rejected item should abort the batch. Preserve input order when callers depend on it. Test a rejection after one success and verify pending resources are released. Use the existing test script and run the module through its real runtime entry point with a synthetic input.
