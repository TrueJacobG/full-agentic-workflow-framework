# Hono

Keep middleware order explicit. Parse input once, pass validated values into domain functions and scope bindings to requests. Exercise routing and authorization with [request tests](https://hono.dev/docs/guides/testing).

Use the project's [validator middleware](https://hono.dev/docs/guides/validation) for each untrusted input and consume `c.req.valid()` results. Type bindings and request variables. Keep environment reads in the adapter. Map expected errors to declared statuses and unexpected failures through one application error handler. Never return exception internals.

Test the same handler through the mounted route with an invalid body, a missing principal and an authorized request. Check that rejected requests never reach storage. Recreate request state for the next call to catch leaked identity.
