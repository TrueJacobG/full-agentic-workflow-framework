# Next.js

Identify the router first. In the App Router, keep data loading server-side where possible. Place the [client boundary](https://nextjs.org/docs/app/getting-started/server-and-client-components) near interactive controls. Check serialized props for private data and test direct navigation as well as transitions.

Keep read authorization next to the server operation. Recheck it on every mutation. Scope cached results to the inputs that determine visibility. After an edit, test a hard reload, client navigation and a second authorized test account with different visibility. Inspect what crosses into the browser.
