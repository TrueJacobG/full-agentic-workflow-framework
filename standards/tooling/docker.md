# Docker

Use the existing local runtime. Confirm the [Colima](https://colima.run/docs/) profile when relevant. Isolate concurrent work with [Compose project names](https://docs.docker.com/compose/how-tos/project-name/), separate ports and distinct test data. Check for explicitly shared volumes before starting services. Start only required dependencies and stop only resources this session owns. Preserve volumes.

Check [service readiness](https://docs.docker.com/compose/how-tos/startup-order/) before tests. Inspect the resolved project identity without printing environment interpolation. If ports or fixed container names collide, use a reviewed override or stop. Never delete persistent volumes to fix a startup failure.

For a local test service verify its health through the application protocol. Run the affected tests with an isolated project name and confirm the original project is still healthy afterward.
