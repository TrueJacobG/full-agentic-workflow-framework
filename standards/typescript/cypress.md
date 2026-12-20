# Cypress

Use isolated data per scenario. Let [retryable queries](https://docs.cypress.io/app/core-concepts/retry-ability) observe eventual UI state. Wait for a meaningful response or visible result. Avoid arbitrary sleeps and repeating writes inside retries.

For a checkout, register the network alias before clicking submit. Trigger the click once. Wait for the matching response, verify the order ID and reload to verify persistence. Keep retry callbacks free of actions. Run the affected spec through the repository's Cypress script against an isolated test service. Check the spec passes independently of execution order.
