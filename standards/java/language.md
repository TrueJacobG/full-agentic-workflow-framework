# Java

Read this for Java source changes. Check the module's release target and CI JDK before using newer syntax. A newer local JDK alone doesn't change the supported language level.

## Model valid states

Prefer final classes and fields where proxies and persistence allow them. Put transitions behind domain methods. A caller should be able to cancel an order through a checked operation, never by setting an arbitrary status. Prefer [records](https://docs.oracle.com/en/java/javase/21/language/records.html) for immutable carriers. Components can reference mutable objects. Copy collections on entry and check whether their elements also need copying.

```java
record Batch(List<String> codes) {
    Batch {
        codes = List.copyOf(codes);
        if (codes.isEmpty()) throw new IllegalArgumentException("Empty batch");
    }
}
```

Here a batch must contain at least one code. Test that changing the caller's original list leaves the batch unchanged. If a valid search has no matches, return an empty collection or zero-length array. Keep an unavailable search distinguishable from a successful empty result.

## Absence and failure

- Use [Optional](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Optional.html) for a lookup that can legitimately miss. Prefer explicit parameters and ordinary fields. Never return a null Optional. For partial updates, model absent, clear and replace separately.
- Use the module's nullability annotations consistently on public boundaries. Reject missing required inputs at construction. Avoid introducing a second annotation family.
- Use a sealed result for a closed set of domain outcomes. On Java 21+, prefer an exhaustive [pattern switch](https://docs.oracle.com/en/java/javase/21/language/pattern-matching-switch.html) so a new variant needs a decision. Prefer pattern matching for type checks and text blocks for readable multiline literals. Keep SQL parameters bound.
- Preserve causes when translating infrastructure exceptions. Keep published enum values stable. Use explicit currency and minor units or retain the existing decimal scale and rounding policy.

Run the affected module's compile and test tasks with the supported toolchain. Cover the valid case, missing input, boundaries and failure. Check consumers when changing a published record or interface.
