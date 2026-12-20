# NestJS

Keep controllers thin and inject collaborators through providers. Test decisions without starting the application. Use [testing modules](https://docs.nestjs.com/fundamentals/testing) for provider wiring, guards and validation.

Use the actual module boundary when testing provider tokens. Replace only the external adapter. For controller behavior include the application's configured pipes and guards in the HTTP test. Check a forbidden call cannot reach the service and a valid one receives converted input.
