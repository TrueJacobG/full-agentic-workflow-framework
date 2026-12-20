# TypeScript

Use strict checking, type-only imports and [narrowing](https://www.typescriptlang.org/docs/handbook/2/narrowing.html) from unknown inputs. Prefer discriminated unions with exhaustive handling, factories and typed domain errors as values. Avoid classes, enums, assertions, non-null overrides, `any`, mutating array methods and internal barrel files. Use `satisfies` where supported. Derive wire types from schemas. Preserve stricter compiler options. Check omitted fields separately from explicit nulls.

For a new Node service match module resolution to the runtime. Prefer `NodeNext` for direct Node execution. Keep `strict`, [checked indexing](https://www.typescriptlang.org/tsconfig/noUncheckedIndexedAccess.html), [exact optional properties](https://www.typescriptlang.org/tsconfig/exactOptionalPropertyTypes.html), `verbatimModuleSyntax`, `isolatedModules`, `noImplicitOverride` and `noFallthroughCasesInSwitch` enabled where compatible. Use `erasableSyntaxOnly` for runtimes that strip types without transforming syntax. Never change compiler settings as incidental cleanup.

Make each variant carry only its valid fields. Use an exhaustive `switch` with a `never` check. A missing lookup returns an explicit absence or domain error. Never silence it with `!` or `as`. Put dependencies in a factory parameter and expose the smallest callable surface. Keep persistence types behind the repository boundary.

For a lookup, return a union such as `{ kind: "found", item: Item } | { kind: "missing" }`. Narrow on kind before accessing item. A missing row is a domain decision. A disconnected database is an operational failure. Test both separately. Use the package typecheck task and check downstream consumers when narrowing a public type.
