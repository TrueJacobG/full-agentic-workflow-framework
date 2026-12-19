# SCSS

Prefer [Sass modules](https://sass-lang.com/documentation/at-rules/use/), shallow selectors and shared tokens. With [CSS Modules](https://github.com/css-modules/css-modules), keep styles local to their owner. Avoid global overrides to fix a single component.

Inspect the compiled selector when overriding a component state. Match the component's ownership boundary and remove accidental specificity escalation. Check hover, focus and disabled styles together and verify an unrelated instance stays unchanged.
