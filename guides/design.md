# Screens and visuals

Start with the user's job, the action they should notice first and one constraint from the actual context. Inspect adjacent screens, design tokens, real content, supplied references and accessible brand assets. Choose one visual idea that reinforces the task. Reuse an existing design system and its spacing scale. A dashboard needs fast comparisons. A product story can give more room to a single image.

Sketch the reading order before styling. Check hierarchy without color. Let alignment, type and whitespace group related items. Remove wrappers, badges, repeated cards, decorative icons, generic gradients, fake charts and oversized heroes that don't convey information. Keep a card when it groups a meaningful unit. Replace placeholder marketing language with specific content. Use original marks when available, reserve image dimensions and label decorative images appropriately.

Verify the built result at a narrow phone, typical laptop and wide desktop. Use the approved browser only. Check longer labels, zoom, keyboard order, focus, contrast, loading, empty, error and disabled states. Test touch without hover. Respect reduced motion. Check overflow and scroll performance under real interaction. Compare screenshots and identify the biggest weakness before a second pass. Don't claim a visual check from source review alone.

For a critique, prioritize findings by impact and identify the screen, evidence and smallest effective change. Keep scope proportional. For the text on a screen use [writing](writing.md).

## Browser features

Check the project browser matrix, then official MDN, web.dev and platform documentation for the specific capability. Use a reviewed Modern Web Guidance installation only if its runtime dependency is pinned. Never fetch the latest executable automatically. Prefer native semantics and browser APIs supported by the project. Verify keyboard interaction, layout, reduced motion and error states in the approved browser. For performance reproduce the interaction and compare traces with the same viewport and device scale.
