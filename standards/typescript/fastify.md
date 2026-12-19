# Fastify

Build the app through a factory, validate request and response schemas, map domain errors at the HTTP boundary and close resources after tests. Use [request injection](https://fastify.dev/docs/latest/Guides/Testing/) to verify status, response fields and access checks.

Register infrastructure before decorators, hooks and routes that use it. Keep plugins encapsulated unless a parent scope needs their exports. Validate body, params, query and required headers. Define [serialization schemas](https://fastify.dev/docs/latest/Reference/Validation-and-Serialization/) for every payload status and test that internal fields stay private. Return the payload from async handlers. Keep one error mapper for unexpected failures and expose only a generic message and request ID.

For a create route, inject a valid request, one with an undeclared write field and one without access. Assert the exact serialized body for each status and verify rejected requests make no write. Test plugin scope by constructing two independent app instances with different dependencies. Close both even after failures.
