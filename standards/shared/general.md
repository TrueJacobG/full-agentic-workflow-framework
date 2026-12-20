# General

Find one comparable implementation and its tests. Keep the public contract stable. Pass dependencies explicitly, separate I/O from decisions and use guard clauses to limit nesting. A function should have one reason to change. Extract a helper when the name explains a real concept.

Improve touched code in proportion to the task. Fix an adjacent weak type or missing edge case while the context is fresh. Include a small change in a related file when necessary. Ask before broader redesigns. Keep unrelated formatting out of the diff. Prefer clear names and short module headers. Preserve required license notices and directives.

Use UUIDs for new entity identifiers, integer minor units with an explicit currency for money and UTC ISO-8601 instants at wire boundaries. Keep date-only values distinct. Preserve existing formats and document conversions with boundary tests.

Prefer existing modules, standard libraries and platform APIs before adding packages. Keep modules single-purpose. When a function passes roughly 30 lines or a third nesting level, look for a domain decision worth naming. Keep a readable straight-line procedure together. Use comments for necessary headers, tool directives and actionable TODOs. Put rationale in the commit or approved specification.
