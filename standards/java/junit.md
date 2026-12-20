# JUnit

Use [JUnit](https://docs.junit.org/current/user-guide/) parameterized cases for boundary tables and [AssertJ](https://github.com/assertj/assertj) for clear expected results. Limit [Mockito](https://site.mockito.org/) to external collaborators. Prefer [Testcontainers](https://java.testcontainers.org/) with an approved local Docker runtime when constraints or SQL semantics matter. Never point tests at a shared production service.

For JUnit 5, use one behavior per case and give parameterized rows meaningful names. Vary zero, the exact limit, one above it, missing values and empty inputs where the contract distinguishes them. Keep setup local. Inject the clock and ID source when they affect the outcome.

Prefer AssertJ in the recommended stack. Assert the exact outcome, including a rejected operation's lack of side effects.

```java
assertThat(result.codes()).containsExactly("A", "B");
assertThatThrownBy(() -> new Batch(List.of()))
    .isInstanceOf(IllegalArgumentException.class)
    .hasMessage("Empty batch");
```

Assert a message only when it is contractual. Otherwise check the type and stable error fields. For a service rejection check persisted state or verify the external writer was untouched. Avoid verifying private call order.

Run the single class first, then the affected module. Inspect uncovered decisions against the 85% changed-logic target. A passing test that also passes with the business condition inverted needs a stronger assertion.
