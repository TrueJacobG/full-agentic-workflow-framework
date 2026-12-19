# Engineering standards

Read only the selected sections that apply to the change. List headings first. For a Cypress test in a TypeScript app, load `typescript` and `cypress`. Skip backend guidance unless the task crosses that boundary.

These are FF preferences. Follow mandatory protections, then repository instructions, enforced checks and consistent nearby examples. Respect the project's runtime and target versions. A link identifies the relevant upstream reference. It doesn't authorize dependency changes.

## general

Find one comparable implementation and its tests. Keep the public contract stable. Pass dependencies explicitly, separate I/O from decisions and use guard clauses to limit nesting. A function should have one reason to change. Extract a helper when the name explains a real concept.

Improve touched code in proportion to the task. Fix an adjacent weak type or missing edge case while the context is fresh. Include a small change in a related file when necessary. Ask before broader redesigns. Keep unrelated formatting out of the diff. Prefer clear names and short module headers. Preserve required license notices and directives.

Use UUIDs for new entity identifiers, integer minor units with an explicit currency for money and UTC ISO-8601 instants at wire boundaries. Keep date-only values distinct. Preserve existing formats and document conversions with boundary tests.

## testing

Agree on observable behavior first. Capture a regression with a failing test, verify the failure, then make the smallest working change. Cover success, boundaries and failure with independent expected values. Supply fixed times and deterministic inputs. Use real collaborators where cheap and fake external I/O at its boundary.

Aim for at least 85% coverage of changed logic. Check untested branches by risk. Run the affected tests, formatter, linter and type checks through repository scripts. Report unverified behavior and skipped checks. Avoid assertions on private helpers or framework internals.

## javascript

Prefer small pure functions and factories. Match the package's [module system](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Modules). Keep shared arrays immutable and avoid hidden module state. Await async work or return the promise. Test rejection and partial failure. Validate data at each entry point. Keep configuration out of business functions.

## typescript

Use strict checking, type-only imports and [narrowing](https://www.typescriptlang.org/docs/handbook/2/narrowing.html) from unknown inputs. Prefer discriminated unions with exhaustive handling, factories and typed domain errors as values. Avoid classes, enums, assertions, non-null overrides, `any`, mutating array methods and internal barrel files. Use `satisfies` where supported. Derive wire types from schemas. Preserve stricter compiler options. Check omitted fields separately from explicit nulls.

## react

Compute derived values during render. Use [effects](https://react.dev/learn/you-might-not-need-an-effect) for external synchronization with cleanup. Keep state near its owner. Reuse existing query hooks and measure before adding memoization. Test empty, loading, failure and successful interactions.

## react-native

Use stable list keys, accessible controls, safe areas and `testID` on interaction targets. Keep long lists virtualized. Cover permission denial and offline recovery where relevant. Check [native behavior](https://reactnative.dev/docs/testing-overview) on the supported device or simulator, including keyboard handling and navigation.

## expo

Respect the installed SDK, native module versions and build profile. Use the existing [Jest setup](https://docs.expo.dev/develop/unit-testing/) for component behavior and a compatible development build for native changes. Get approval for native regeneration, builds, distribution and updates.

## nextjs

Identify the router first. In the App Router, keep data loading server-side where possible. Place the [client boundary](https://nextjs.org/docs/app/getting-started/server-and-client-components) near interactive controls. Check serialized props for private data and test direct navigation as well as transitions.

## vue

Use [computed properties](https://vuejs.org/guide/essentials/computed.html) for derived data and watchers for side effects. Keep props read-only and emit named events. Match the surrounding API style.

## fastify

Build the app through a factory, validate request and response schemas, map domain errors at the HTTP boundary and close resources after tests. Use [request injection](https://fastify.dev/docs/latest/Guides/Testing/) to verify status, response fields and access checks.

## hono

Keep middleware order explicit. Parse input once, pass validated values into domain functions and scope bindings to requests. Exercise routing and authorization with [request tests](https://hono.dev/docs/guides/testing).

## express

Check the installed major version before changing [async error handling](https://expressjs.com/en/guide/error-handling.html). Forward failures exactly once. Keep error middleware after routes and test the public failure envelope.

## nestjs

Keep controllers thin and inject collaborators through providers. Test decisions without starting the application. Use [testing modules](https://docs.nestjs.com/fundamentals/testing) for provider wiring, guards and validation.

## zod

Parse external inputs once with [schemas](https://zod.dev/basics). Infer types from validated values and handle failed parsing explicitly. Reject unexpected write fields where the contract permits. Redact raw payloads from error messages.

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

## spring-boot

Use constructor injection, validate request DTOs and separate persistence entities from API responses. Keep transaction scope around the business write. Prefer [focused tests](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html) for web or persistence behavior. Reserve application startup for wiring and end-to-end checks.

## junit

Use [JUnit](https://docs.junit.org/current/user-guide/) parameterized cases for boundary tables and [AssertJ](https://github.com/assertj/assertj) for clear expected results. Limit [Mockito](https://site.mockito.org/) to external collaborators. Prefer [Testcontainers](https://java.testcontainers.org/) with an approved local Docker runtime when constraints or SQL semantics matter. Never point tests at a shared production service.

## cucumber

Describe one business outcome per scenario in domain language. Keep data local to each scenario and isolate [scenario state](https://cucumber.io/docs/cucumber/state/). Put technical setup in fixtures. Use ordinary unit tests for exhaustive input permutations.

## gradle

Use the repository's reviewed [Gradle wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html) and the narrowest relevant module task. Verify distribution provenance before accepting wrapper changes. For [Maven](https://maven.apache.org/wrapper/), follow the same policy with the existing reactor and profiles.

## ruby

Match the pinned [Ruby](https://docs.ruby-lang.org/en/master/) version. Prefer frozen string literals, small public methods and explicit inputs. Avoid changing global classes. Rescue specific exceptions near recovery and preserve actionable context. Respect [RuboCop](https://rubocop.org/) settings.

## rails

Keep controllers focused on request handling. Put invariants on the responsible model and extract a service object for multi-step operations. Validate authorization and permitted fields. Check query counts and transaction scope. Use [Rails integration tests and Minitest](https://guides.rubyonrails.org/testing.html) or existing [RSpec](https://rspec.info/) request specs for visible behavior.

## rvm

Honor the project's [RVM](https://rvm.io/workflow/projects) version and gemset after reviewing repository startup instructions. Use [Bundler](https://guides.rubygems.org/using_bundler_in_applications/) with the existing lockfile. Avoid global gem changes and unrelated dependency resolution.

## python

For scripts, separate argument parsing, typed transformations and file I/O. Use context managers and specific exceptions. Preserve the source and reject accidental overwrites. For [CSV](https://docs.python.org/3/library/csv.html), establish encoding, delimiter and newline handling. Report record counts and rejected rows without raw personal data.

Use temporary directories and small synthetic fixtures with [pytest](https://docs.pytest.org/en/stable/how-to/tmp_path.html) or [unittest](https://docs.python.org/3/library/unittest.html). Test malformed rows, empty inputs and repeated execution. Follow the existing type checker, [Ruff](https://docs.astral.sh/ruff/) configuration and [uv lockfile](https://docs.astral.sh/uv/concepts/projects/sync/) where present.

## excel

Identify the workbook, sheet, header row, date system and expected types before transforming data. Preserve leading zeros in identifiers. Decide how to treat blanks, duplicate keys and currency precision. Use [pandas](https://pandas.pydata.org/docs/reference/api/pandas.read_excel.html) or [Polars](https://docs.pola.rs/user-guide/io/excel/) for tabular analysis and [openpyxl](https://openpyxl.readthedocs.io/en/stable/tutorial.html) for cell-level edits in compatible workbooks.

Distinguish formulas from cached results. Check for unsupported drawings, macros and external links before round-tripping a file. Treat imported text as data. Avoid generating formulas from untrusted cells. Save to a new path, reopen and reconcile row counts, totals, formulas and representative cells. Flag stale or unverifiable calculated values.

## rust

Prefer the standard library for small tools. Return [Result](https://doc.rust-lang.org/book/ch09-02-recoverable-errors-with-result.html) for recoverable failures. Avoid unchecked unwraps on input and unnecessary allocation. Use the existing Cargo toolchain, rustfmt, Clippy and focused tests. Benchmark before optimizing.

## go

Prefer the standard library and the existing module. Return errors with context and close resources promptly. Keep concurrency bounded and propagate cancellation. Run gofmt and focused [Go tests](https://go.dev/doc/tutorial/add-a-test), including invalid input.

## api

Validate request shapes and authorize every resource access. Explicitly select response fields. Preserve published envelopes. Consider [Problem Details](https://www.rfc-editor.org/rfc/rfc9457.html) for new APIs. Test unauthorized access, duplicate requests and pagination boundaries. Keep diagnostics free of credentials and personal data.

## sql

Use parameterized queries, explicit columns, indexed lookup paths and stable ordering. Review generated SQL for locks and data loss. Add forward migrations and preserve compatibility through deployment. Never edit applied migrations. Test only with approved local databases.

Keep [PostgreSQL transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html) short. Account for [implicit commits in MySQL](https://dev.mysql.com/doc/refman/8.4/en/implicit-commit.html). Verify [SQLite foreign key enforcement](https://sqlite.org/foreignkeys.html) per connection. Follow existing [Drizzle](https://orm.drizzle.team/docs/migrations) or [Prisma](https://www.prisma.io/docs/orm/prisma-migrate) migration conventions. Require approval before changing schemas.

## docker

Use the existing local runtime. Confirm the [Colima](https://colima.run/docs/) profile when relevant. Isolate concurrent work with [Compose project names](https://docs.docker.com/compose/how-tos/project-name/), separate ports and distinct test data. Check for explicitly shared volumes before starting services. Start only required dependencies and stop only resources this session owns. Preserve volumes.

## packages

Use the repository's declared manager and lockfile. Prefer the locked restore procedure for [pnpm](https://pnpm.io/cli/install), [npm](https://docs.npmjs.com/cli/v11/commands/npm-ci/), [Yarn](https://yarnpkg.com/cli/install) or [Bun](https://bun.sh/docs/pm/cli/install). Inspect unfamiliar lifecycle hooks first. Ask before changing manifests, lockfiles, registries or trust settings. Report drift instead of silently regenerating dependencies.

## biome

Respect the workspace's [Biome](https://biomejs.dev/guides/getting-started/), [ESLint](https://eslint.org/docs/latest/use/configure/) and [Prettier](https://prettier.io/docs/configuration) ownership boundaries. Apply the configured formatter to touched paths and inspect the resulting diff. Address diagnostics at their cause. Avoid broad suppressions and incidental file churn.
