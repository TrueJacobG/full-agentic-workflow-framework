# Engineering standards

Read only the selected sections that apply to the change. List headings first. For a Cypress test in a TypeScript app, load `typescript` and `cypress`. Skip backend guidance unless the task crosses that boundary.

These are FF preferences. Follow mandatory protections, then repository instructions, enforced checks and consistent nearby examples. Respect the project's runtime and target versions. A link identifies the relevant upstream reference. It doesn't authorize dependency changes.

## general

Find one comparable implementation and its tests. Keep the public contract stable. Pass dependencies explicitly, separate I/O from decisions and use guard clauses to limit nesting. A function should have one reason to change. Extract a helper when the name explains a real concept.

Improve touched code in proportion to the task. Fix an adjacent weak type or missing edge case while the context is fresh. Include a small change in a related file when necessary. Ask before broader redesigns. Keep unrelated formatting out of the diff. Prefer clear names and short module headers. Preserve required license notices and directives.

Use UUIDs for new entity identifiers, integer minor units with an explicit currency for money and UTC ISO-8601 instants at wire boundaries. Keep date-only values distinct. Preserve existing formats and document conversions with boundary tests.

Prefer existing modules, standard libraries and platform APIs before adding packages. Keep modules single-purpose. When a function passes roughly 30 lines or a third nesting level, look for a domain decision worth naming. Keep a readable straight-line procedure together. Use comments for necessary headers, tool directives and actionable TODOs. Put rationale in the commit or approved specification.

## testing

Agree on observable behavior first. Capture a regression with a failing test, verify the failure, then make the smallest working change. Cover success, boundaries and failure with independent expected values. Supply fixed times and deterministic inputs. Use real collaborators where cheap and fake external I/O at its boundary.

Aim for at least 85% coverage of changed logic. Check untested branches by risk. Run the affected tests, formatter, linter and type checks through repository scripts. Report unverified behavior and skipped checks. Avoid assertions on private helpers or framework internals.

## javascript

Prefer small pure functions and factories. Match the package's [module system](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Modules). Keep shared arrays immutable and avoid hidden module state. Await async work or return the promise. Test rejection and partial failure. Validate data at each entry point. Keep configuration out of business functions.

For new Node services prefer ESM and the `node:` prefix. Validate startup settings once and inject the resulting configuration. Keep imports free of listeners, timers and connections. Close owned resources after tests and on shutdown. Bound parallel calls, propagate cancellation where supported and exercise a partial failure.

## typescript

Use strict checking, type-only imports and [narrowing](https://www.typescriptlang.org/docs/handbook/2/narrowing.html) from unknown inputs. Prefer discriminated unions with exhaustive handling, factories and typed domain errors as values. Avoid classes, enums, assertions, non-null overrides, `any`, mutating array methods and internal barrel files. Use `satisfies` where supported. Derive wire types from schemas. Preserve stricter compiler options. Check omitted fields separately from explicit nulls.

For a new Node service match module resolution to the runtime. Prefer `NodeNext` for direct Node execution. Keep `strict`, [checked indexing](https://www.typescriptlang.org/tsconfig/noUncheckedIndexedAccess.html), [exact optional properties](https://www.typescriptlang.org/tsconfig/exactOptionalPropertyTypes.html), `verbatimModuleSyntax`, `isolatedModules`, `noImplicitOverride` and `noFallthroughCasesInSwitch` enabled where compatible. Use `erasableSyntaxOnly` for runtimes that strip types without transforming syntax. Never change compiler settings as incidental cleanup.

Make each variant carry only its valid fields. Use an exhaustive `switch` with a `never` check. A missing lookup returns an explicit absence or domain error. Never silence it with `!` or `as`. Put dependencies in a factory parameter and expose the smallest callable surface. Keep persistence types behind the repository boundary.

## react

Compute derived values during render. Use [effects](https://react.dev/learn/you-might-not-need-an-effect) for external synchronization with cleanup. Keep state near its owner. Reuse existing query hooks and measure before adding memoization. Test empty, loading, failure and successful interactions.

Place event-driven work in handlers. Keep server state in the existing query layer. Reset an editor on a change of identity with a [key](https://react.dev/learn/preserving-and-resetting-state) when a fresh form is intended. Preserve unsaved input across unrelated refreshes. With [React Compiler](https://react.dev/learn/react-compiler/introduction) enabled, avoid adding manual `memo`, `useMemo` or `useCallback` by default. Keep existing memoization until tests and profiling justify removal.

Exercise invalid submissions, retry after server failure and focus recovery. Prevent duplicate writes while pending. Check narrow widths, keyboard navigation and long translations. Use `data-testid`, userEvent and MSW for changed interactions where available.

## react-native

Use stable list keys, accessible controls, safe areas and `testID` on interaction targets. Keep long lists virtualized. Cover permission denial and offline recovery where relevant. Check [native behavior](https://reactnative.dev/docs/testing-overview) on the supported device or simulator, including keyboard handling and navigation.

Use stable entity IDs. If the project uses [FlashList](https://shopify.github.io/flash-list/docs/fundamentals/performance/), supply item types for mixed rows and verify recycled cells never keep a previous item's selection. Avoid fresh object props in hot render paths. Test rapid scrolling, dynamic text and screen focus restoration.

Prefer [Reanimated](https://docs.swmansion.com/react-native-reanimated/docs/guides/performance/) worklets or supported native-driver animations for frequent updates. Respect reduced motion. Check a release build on a representative low-end device for performance-sensitive changes. Identify simulator-only evidence explicitly.

## expo

Respect the installed SDK, native module versions and build profile. Use the existing [Jest setup](https://docs.expo.dev/develop/unit-testing/) for component behavior and a compatible development build for native changes. Get approval for native regeneration, builds, distribution and updates.

Use the existing secure storage adapter for sensitive runtime values. Plan recovery if [SecureStore](https://docs.expo.dev/versions/latest/sdk/securestore/) becomes unavailable. Exclude sensitive state from ordinary persisted caches. Verify cold launch, a denied permission and recovery from backgrounding for affected flows. Run the project's approved [Expo Doctor](https://docs.expo.dev/develop/tools/) check after dependency changes.

## nextjs

Identify the router first. In the App Router, keep data loading server-side where possible. Place the [client boundary](https://nextjs.org/docs/app/getting-started/server-and-client-components) near interactive controls. Check serialized props for private data and test direct navigation as well as transitions.

## vue

Use [computed properties](https://vuejs.org/guide/essentials/computed.html) for derived data and watchers for side effects. Keep props read-only and emit named events. Match the surrounding API style.

## fastify

Build the app through a factory, validate request and response schemas, map domain errors at the HTTP boundary and close resources after tests. Use [request injection](https://fastify.dev/docs/latest/Guides/Testing/) to verify status, response fields and access checks.

Register infrastructure before decorators, hooks and routes that use it. Keep plugins encapsulated unless a parent scope needs their exports. Validate body, params, query and required headers. Define [serialization schemas](https://fastify.dev/docs/latest/Reference/Validation-and-Serialization/) for every payload status and test that internal fields stay private. Return the payload from async handlers. Keep one error mapper for unexpected failures and expose only a generic message and request ID.

## hono

Keep middleware order explicit. Parse input once, pass validated values into domain functions and scope bindings to requests. Exercise routing and authorization with [request tests](https://hono.dev/docs/guides/testing).

Use the project's [validator middleware](https://hono.dev/docs/guides/validation) for each untrusted input and consume `c.req.valid()` results. Type bindings and request variables. Keep environment reads in the adapter. Map expected errors to declared statuses and unexpected failures through one application error handler. Never return exception internals.

## express

Check the installed major version before changing [async error handling](https://expressjs.com/en/guide/error-handling.html). Forward failures exactly once. Keep error middleware after routes and test the public failure envelope.

## nestjs

Keep controllers thin and inject collaborators through providers. Test decisions without starting the application. Use [testing modules](https://docs.nestjs.com/fundamentals/testing) for provider wiring, guards and validation.

## zod

Parse external inputs once with [schemas](https://zod.dev/basics). Infer types from validated values and handle failed parsing explicitly. Reject unexpected write fields where the contract permits. Redact raw payloads from error messages.

Use branded identifiers when two valid strings could be accidentally swapped. Distinguish schema input from output when transformations apply. Restrict coercion to known representations. For example, test a literal false string before accepting a boolean query flag. Put shared wire schemas next to their consumers' contract tests.

## tanstack-query

Include all inputs that change a result in the [query key](https://tanstack.com/query/latest/docs/framework/react/guides/query-keys). Invalidate affected data after writes and verify recovery from optimistic update failure.

## vitest

Use the repository's [Vitest](https://vitest.dev/guide/) project and environment. Reset mocks and restore timers per test. Run the affected suite once outside watch mode.

## jest

Return or await [asynchronous assertions](https://jestjs.io/docs/asynchronous). Verify failure paths cannot pass without an assertion. Restore spies and timers after each case.

## testing-library

Select stable `data-testid` or `testID` values where supported. Use [userEvent](https://testing-library.com/docs/user-event/intro/) to exercise interactions and [MSW](https://mswjs.io/docs/) for network behavior. Reset handlers per test and fail on unexpected requests. Assert accessible outcomes separately.

## cypress

Use isolated data per scenario. Let [retryable queries](https://docs.cypress.io/app/core-concepts/retry-ability) observe eventual UI state. Wait for a meaningful response or visible result. Avoid arbitrary sleeps and repeating writes inside retries.

## playwright

Follow [test isolation](https://playwright.dev/docs/best-practices) with a fresh context and dedicated test account where authorized. Use stable locators and retrying assertions. Keep traces with sensitive browser data out of shared artifacts.

## maestro

Keep one mobile journey per [flow](https://docs.maestro.dev/). Establish starting state, select elements by stable ID and verify visible outcomes. Use a dedicated test device and protect personal app data.

## vite

Treat [client-exposed configuration](https://vite.dev/guide/env-and-mode) as public. Use the existing mode and build scripts. Verify the production build when changing bundling or asset paths.

## tailwind

Reuse theme tokens and map component variants to [complete class names](https://tailwindcss.com/docs/detecting-classes-in-source-files). Check responsive layouts, focus and dark mode where supported.

## scss

Prefer [Sass modules](https://sass-lang.com/documentation/at-rules/use/), shallow selectors and shared tokens. With [CSS Modules](https://github.com/css-modules/css-modules), keep styles local to their owner. Avoid global overrides to fix a single component.

## accessibility

Test keyboard traversal, visible focus, labels, contrast and errors against [WCAG 2.2](https://www.w3.org/TR/WCAG22/). Check text expansion and locale-specific dates and numbers. Protect translation keys, placeholders and plural forms during sync. Flag unexpected deletions.

## java

Respect the configured toolchain. Prefer immutable values, [records](https://docs.oracle.com/en/java/javase/21/language/records.html) for compatible data carriers and explicit constructors for required collaborators. Keep domain state changes behind meaningful methods. Model expected failures explicitly and preserve causes when translating exceptions.

Prefer final fields and immutable domain objects. Copy mutable collections at construction. Avoid public setters for state transitions. On Java 21+ consider sealed hierarchies and [pattern switches](https://docs.oracle.com/en/java/javase/21/language/pattern-matching-switch.html) for closed outcomes. Keep enum values stable when published. Represent money with explicit currency and minor units, or preserve existing decimal scale and rounding conventions.

## spring-boot

Use constructor injection, validate request DTOs and separate persistence entities from API responses. Keep transaction scope around the business write. Prefer [focused tests](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html) for web or persistence behavior. Reserve application startup for wiring and end-to-end checks.

Group behavior by domain. Keep controllers responsible for HTTP mapping, services for use cases and repositories for persistence. Avoid lazy entity traversal during serialization. Exercise the actual [transaction boundary](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html) when rollback matters. A call within the same instance bypasses proxy interception in default proxy mode. Verify rollback with a failing second write and an independent read.

## junit

Use [JUnit](https://docs.junit.org/current/user-guide/) parameterized cases for boundary tables and [AssertJ](https://github.com/assertj/assertj) for clear expected results. Limit [Mockito](https://site.mockito.org/) to external collaborators. Prefer [Testcontainers](https://java.testcontainers.org/) with an approved local Docker runtime when constraints or SQL semantics matter. Never point tests at a shared production service.

## cucumber

Describe one business outcome per scenario in domain language. Keep data local to each scenario and isolate [scenario state](https://cucumber.io/docs/cucumber/state/). Put technical setup in fixtures. Use ordinary unit tests for exhaustive input permutations.

## gradle

Use the repository's reviewed [Gradle wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html) and the narrowest relevant module task. Verify distribution provenance before accepting wrapper changes. For [Maven](https://maven.apache.org/wrapper/), follow the same policy with the existing reactor and profiles.

Use the toolchain selected by the build. Inspect changes to [dependency locks](https://docs.gradle.org/current/userguide/dependency_locking.html) independently of generated build output. Run the affected module's verification tasks and consumer checks for a public API change. Never regenerate wrappers or locks during ordinary environment restoration.

## ruby

Match the pinned [Ruby](https://docs.ruby-lang.org/en/master/) version. Prefer frozen string literals, small public methods and explicit inputs. Avoid changing global classes. Rescue specific exceptions near recovery and preserve actionable context. Respect [RuboCop](https://rubocop.org/) settings.

Prefer `# frozen_string_literal: true` on new files where compatible. Name predicates with `?`. Reserve bang variants for meaningful differences from a safer counterpart. Accept keyword arguments for easily confused inputs. Make a service's public entry point small and return a clear outcome. Keep globals, implicit network calls and data writes out of initializers.

## rails

Keep controllers focused on request handling. Put invariants on the responsible model and extract a service object for multi-step operations. Validate authorization and permitted fields. Check query counts and transaction scope. Use [Rails integration tests and Minitest](https://guides.rubyonrails.org/testing.html) or existing [RSpec](https://rspec.info/) request specs for visible behavior.

Scope reads to the authorized owner before looking up an ID. Use [eager loading](https://guides.rubyonrails.org/active_record_querying.html) for associations traversed by serializers and verify the query count with multiple records. Enforce uniqueness in the database. Keep irreversible external actions out of the transaction. Test [commit callbacks](https://guides.rubyonrails.org/active_record_callbacks.html) or the existing job handoff on both success and rollback.

For RSpec, name the observable behavior, keep fixtures local and create only records the example needs. Cover validation failure, a different owner's record and repeated submission in request specs.

## rvm

Honor the project's [RVM](https://rvm.io/workflow/projects) version and gemset after reviewing repository startup instructions. Use [Bundler](https://guides.rubygems.org/using_bundler_in_applications/) with the existing lockfile. Avoid global gem changes and unrelated dependency resolution.

## python

For scripts, separate argument parsing, typed transformations and file I/O. Use context managers and specific exceptions. Preserve the source and reject accidental overwrites. For [CSV](https://docs.python.org/3/library/csv.html), establish encoding, delimiter and newline handling. Report record counts and rejected rows without raw personal data.

Use temporary directories and small synthetic fixtures with [pytest](https://docs.pytest.org/en/stable/how-to/tmp_path.html) or [unittest](https://docs.python.org/3/library/unittest.html). Test malformed rows, empty inputs and repeated execution. Follow the existing type checker, [Ruff](https://docs.astral.sh/ruff/) configuration and [uv lockfile](https://docs.astral.sh/uv/concepts/projects/sync/) where present.

Annotate parameters and returns. Prefer built-in generics, union syntax and [frozen dataclasses](https://docs.python.org/3/library/dataclasses.html) for internal records. Validate external input before use. Where Pydantic v2 is installed, consider [strict validation](https://docs.pydantic.dev/latest/concepts/strict_mode/) for fields where conversion could hide bad input. Keep the existing mypy or Pyright checks strict.

Use [argparse](https://docs.python.org/3/library/argparse.html) for standalone script options. Keep progress on stderr and machine-readable results on stdout. Return nonzero on incomplete work. Validate destinations before writing and clean up temporary output on failure. Process large inputs in bounded batches. Reconcile input rows against accepted and rejected rows.

## excel

Identify the workbook, sheet, header row, date system and expected types before transforming data. Preserve leading zeros in identifiers. Decide how to treat blanks, duplicate keys and currency precision. Use [pandas](https://pandas.pydata.org/docs/reference/api/pandas.read_excel.html) or [Polars](https://docs.pola.rs/user-guide/io/excel/) for tabular analysis and [openpyxl](https://openpyxl.readthedocs.io/en/stable/tutorial.html) for cell-level edits in compatible workbooks.

Distinguish formulas from cached results. Check for unsupported drawings, macros and external links before round-tripping a file. Treat imported text as data. Avoid generating formulas from untrusted cells. Save to a new path, reopen and reconcile row counts, totals, formulas and representative cells. Flag stale or unverifiable calculated values.

Specify expected join cardinality and reject duplicate lookup keys before merging. Distinguish empty cells, zero and text such as `NA`. Parse monetary decimals from source strings with [Decimal](https://docs.python.org/3/library/decimal.html) and apply an explicit rounding policy. Reconcile totals by currency, never across currencies. Validate with a fixture containing a leading-zero ID, blank cell, duplicate key and non-ASCII label.

## rust

Prefer the standard library for small tools. Return [Result](https://doc.rust-lang.org/book/ch09-02-recoverable-errors-with-result.html) for recoverable failures. Avoid unchecked unwraps on input and unnecessary allocation. Use the existing Cargo toolchain, rustfmt, Clippy and focused tests. Benchmark before optimizing.

## go

Prefer the standard library and the existing module. Return errors with context and close resources promptly. Keep concurrency bounded and propagate cancellation. Run gofmt and focused [Go tests](https://go.dev/doc/tutorial/add-a-test), including invalid input.

## api

Validate request shapes and authorize every resource access. Explicitly select response fields. Preserve published envelopes. Consider [Problem Details](https://www.rfc-editor.org/rfc/rfc9457.html) for new APIs. Test unauthorized access, duplicate requests and pagination boundaries. Keep diagnostics free of credentials and personal data.

For new public routes prefer an explicit version and bounded request sizes. Verify resource ownership in the service. Require idempotency for retryable creates where duplicates would cause harm. Test retries with the same key and a changed payload. Use bounded keyset pagination with a unique tiebreaker. Route responses through explicit DTOs. Avoid personal information in URLs. Limit logs to approved identifiers and safe diagnostic fields.

## sql

Use parameterized queries, explicit columns, indexed lookup paths and stable ordering. Review generated SQL for locks and data loss. Add forward migrations and preserve compatibility through deployment. Never edit applied migrations. Test only with approved local databases.

Keep [PostgreSQL transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html) short. Account for [implicit commits in MySQL](https://dev.mysql.com/doc/refman/8.4/en/implicit-commit.html). Verify [SQLite foreign key enforcement](https://sqlite.org/foreignkeys.html) per connection. Follow existing [Drizzle](https://orm.drizzle.team/docs/migrations) or [Prisma](https://www.prisma.io/docs/orm/prisma-migrate) migration conventions. Require approval before changing schemas.

Declare nullability, uniqueness and checks in the database. Give each [foreign key](https://www.postgresql.org/docs/current/ddl-constraints.html) an explicit delete policy and cover referencing columns with an appropriate index. Check existing composite indexes before adding another. Batch related lookups and inspect query plans against representative local data. Keep remote calls outside transactions.

For a live table, add compatible columns, backfill in bounded batches and remove the old representation in a later approved release. Check old and new consumers against the intermediate schema. Review timeout and recovery behavior. A reversible deployment can still leave irreversible data changes.

## docker

Use the existing local runtime. Confirm the [Colima](https://colima.run/docs/) profile when relevant. Isolate concurrent work with [Compose project names](https://docs.docker.com/compose/how-tos/project-name/), separate ports and distinct test data. Check for explicitly shared volumes before starting services. Start only required dependencies and stop only resources this session owns. Preserve volumes.

Check [service readiness](https://docs.docker.com/compose/how-tos/startup-order/) before tests. Inspect the resolved project identity without printing environment interpolation. If ports or fixed container names collide, use a reviewed override or stop. Never delete persistent volumes to fix a startup failure.

## packages

Use the repository's declared manager and lockfile. Prefer the locked restore procedure for [pnpm](https://pnpm.io/cli/install), [npm](https://docs.npmjs.com/cli/v11/commands/npm-ci/), [Yarn](https://yarnpkg.com/cli/install) or [Bun](https://bun.sh/docs/pm/cli/install). Inspect unfamiliar lifecycle hooks first. Ask before changing manifests, lockfiles, registries or trust settings. Report drift instead of silently regenerating dependencies.

## biome

Respect the workspace's [Biome](https://biomejs.dev/guides/getting-started/), [ESLint](https://eslint.org/docs/latest/use/configure/) and [Prettier](https://prettier.io/docs/configuration) ownership boundaries. Apply the configured formatter to touched paths and inspect the resulting diff. Address diagnostics at their cause. Avoid broad suppressions and incidental file churn.

## backend

Keep transport, business rules and storage in the owning domain. A route authenticates, validates, calls one use case and maps the outcome. Services accept dependencies explicitly. Persistence adapters map rows to domain values. Compose the app once at startup. Avoid internal re-export layers and additional abstractions for single-use helpers.

For long-running services configure timeouts, proxy trust and CORS for the actual deployment. A request ID should connect safe logs to a generic failure response. On shutdown stop accepting traffic, let active requests finish within a bound and close pools. Make scheduled jobs idempotent and coordinate ownership across replicas.

## openapi

For an existing [OpenAPI](https://spec.openapis.org/oas/latest.html) contract verify operation IDs, auth requirements, accepted content types, required fields and status-specific response schemas. Preserve missing vs nullable fields. Use the repository generator and inspect the contract diff. Check a previous consumer against the new schema before releasing a shared change.

## postgresql

Prefer `timestamptz` for instants. Preserve date-only values as dates. Keep exact numerics out of lossy conversions. Use identity columns for new integer keys when compatible. On busy tables consider [concurrent index creation](https://www.postgresql.org/docs/current/sql-createindex.html) in a separately reviewed migration. Verify the runner can execute it outside a transaction block and check for an invalid index after interruption.

## mysql

Verify the deployed engine, server version, SQL mode, collation and time zone before treating local results as representative. Check whether a change needs a table copy or write lock. Separate schema changes from backfills when [implicit commits](https://dev.mysql.com/doc/refman/8.4/en/implicit-commit.html) affect recovery. Test Unicode comparison and case sensitivity for unique keys.

## sqlite

Verify [foreign key enforcement](https://sqlite.org/foreignkeys.html) when opening each connection. Check transaction contention with a temporary file-backed database when multiple connections matter. Keep fixtures separate from user data.

## drizzle

Keep the schema, migration history and deployed shape aligned. Use the project's [migration workflow](https://orm.drizzle.team/docs/migrations) and inspect generated SQL for accidental drops and inferred renames. Require explicit delete semantics. Validate JSON columns on read. Preserve numeric precision when mapping rows into application types.

## prisma

Review [generated migrations](https://www.prisma.io/docs/orm/prisma-migrate/workflows/customizing-migrations) for destructive drop-and-create operations before applying a rename. Keep the project's generated client synchronized. Verify relation loading, selected fields and pagination with realistic local fixtures. Never reset a shared database to resolve drift.

## maven

Select the project's wrapper and JDK. Scope a [multi-module build](https://maven.apache.org/guides/mini/guide-multiple-modules.html) to changed modules and required dependencies. Include affected dependents when contracts change. Verify test profiles target only approved local resources.

## pnpm

Restore from the workspace root with a frozen lockfile. Use [workspace filters](https://pnpm.io/filtering) for focused checks. Include affected consumers of changed shared packages. Treat a lockfile mismatch as a decision point. Preserve toolchain pins and build-script restrictions.

## colima

Check the active Docker context and [Colima profile](https://colima.run/docs/profiles/) before starting resources. Respect the project's CPU architecture and runtime. Reuse an approved running profile. Avoid switching the global context or stopping a shared VM for a single task.

## i18n

Use existing message keys and plural conventions. Use [locale-aware formatting](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Intl) for currencies, numbers and dates. On mobile check [device locale changes](https://docs.expo.dev/versions/latest/sdk/localization/) and right-to-left layouts. For a translation sync compare locale coverage, duplicate keys, interpolation tokens and plural forms. Escalate unexpected removals or unrelated generated changes.
