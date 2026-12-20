# Running parallel checkouts

Use this procedure before starting services for an isolated task. Skip it for work that needs no services.

1. Check the repository launcher, test configuration and active sessions. Reuse an existing isolation mechanism. Identify ports, containers, persistent storage, background jobs and external effects. Never load a private environment file or copy credentials between checkouts.
2. Choose a unique public instance label such as `ff-<task>-<slot>`. Keep the private session ID out of resource names. Keep the instance name and assigned ports in the current private task note. Prefer a dynamically allocated localhost port. Otherwise check the approved port range, bind once and retry a collision without terminating the other listener.
3. For Docker Compose use `docker compose -p ff-<task>-<slot> up -d` only after reviewing the services and obtaining permission. Check explicit container names, published host ports, bind mounts, external networks and named volumes. A project name alone cannot isolate those. Use reviewed overrides or stop and ask.
4. Use local disposable databases and Redis instances with distinct storage. Check the application's resolved target through sanitized status information before migrations or tests. Never share a queue with another task. Disable scheduled jobs and real webhooks in the test instance.
5. Keep dependency trees, mutable build caches, downloads and test reports separate. Use the chosen agent browser with a fresh test context and local base URL. Never take over a personal profile.
6. Stop only processes started by this session. For Compose verify the project and use the same project name to stop its services. Preserve volumes. Remove only reviewed disposable artifacts created by the task, using a scoped repository cleanup command. If the origin of a file is unclear, leave it and report the blocked cleanup.
