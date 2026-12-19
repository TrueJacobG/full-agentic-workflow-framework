# Cucumber

Describe one business outcome per scenario in domain language. Keep data local to each scenario and isolate [scenario state](https://cucumber.io/docs/cucumber/state/). Put technical setup in fixtures. Use ordinary unit tests for exhaustive input permutations.

Use Cucumber when an acceptance criterion benefits from a shared example. Keep the scenario independent of screen structure and database columns.

```gherkin
Scenario: A cancelled booking releases its place only once
  Given a full class with one confirmed booking
  When the customer cancels that booking twice
  Then one place is available
  And the customer receives one cancellation notice
```

Give each scenario its own booking and fake notification sink. Keep step definitions thin and share state through the existing scenario-scoped fixture. Avoid static mutable state and hidden dependencies on scenario order. Run the scenario alone and in the suite through the project's runner. Check that undefined and ambiguous steps fail verification.
