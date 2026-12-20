# Spring Boot

Use constructor injection, validate request DTOs and separate persistence entities from API responses. Keep transaction scope around the business write. Prefer [focused tests](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html) for web or persistence behavior. Reserve application startup for wiring and end-to-end checks.

Group behavior by domain. Keep controllers responsible for HTTP mapping, services for use cases and repositories for persistence. Avoid lazy entity traversal during serialization. Exercise the actual [transaction boundary](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html) when rollback matters. A call within the same instance bypasses proxy interception in default proxy mode. Verify rollback with a failing second write and an independent read.

## Changing an endpoint

1. Inject required collaborators through the [constructor](https://docs.spring.io/spring-framework/reference/core/beans/dependencies/factory-collaborators.html) into final fields. Avoid field injection. A long parameter list is a reason to check whether the service owns multiple use cases.
2. Map request fields explicitly. Keep ownership checks in the use case so a second entry point cannot skip them. Scope the repository lookup to the authorized owner. Test another owner's identifier and confirm no write occurs.
3. For an update, load and validate the aggregate, apply the transition and persist the result inside the transaction. Keep remote calls outside it. Check the project's event delivery strategy when a later notification must survive a retry.
4. Map expected errors once through the established exception handler. Test the public response for invalid input and a conflicting update. Verify internal fields stay out of JSON.

For Flyway or Liquibase, add a new migration or changeset using the repository naming convention. Never edit applied history. Test the upgrade from the previous schema using an approved local database. Verify the old application can still read during a rolling deployment. Follow the SQL guide for backfills.
