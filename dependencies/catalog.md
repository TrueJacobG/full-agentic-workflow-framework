# Upstream skill selection

Resolve every row against the exact repository revision in [pins.json](pins.json). The third column is the upstream front matter name. Select a folder only after [publisher and change review](README.md). Never install the whole plugin to obtain one skill. A selected skill can still request external actions.

| Repository | Folder | Skill | Purpose |
| --- | --- | --- | --- |
| mattpocock/skills | skills/productivity/grilling | grilling | Clarify material choices before work. |
| mattpocock/skills | skills/productivity/grill-me | grill-me | Start an interview explicitly. Requires grilling. |
| mattpocock/skills | skills/productivity/handoff | handoff | Prepare a compact continuation. |
| mattpocock/skills | skills/productivity/writing-for-agents | writing-for-agents | Edit agent instructions. |
| mattpocock/skills | skills/engineering/domain-modeling | domain-modeling | Resolve ambiguous domain vocabulary. |
| mattpocock/skills | skills/engineering/codebase-design | codebase-design | Review module boundaries. |
| mattpocock/skills | skills/engineering/diagnosing-bugs | diagnosing-bugs | Reproduce and isolate a defect. Review the shell template first. |
| mattpocock/skills | skills/engineering/tdd | tdd | Test agreed behavior incrementally. |
| mattpocock/skills | skills/engineering/code-review | code-review | Review the implementation against the agreed task. |
| mattpocock/skills | skills/engineering/prototype | prototype | Explore an uncertain approach in isolation. |
| mattpocock/skills | skills/engineering/improve-codebase-architecture | improve-codebase-architecture | Evaluate architectural options during an audit. |
| mattpocock/skills | skills/engineering/to-spec | to-spec | Publish a specification when authorized. |
| mattpocock/skills | skills/engineering/to-tickets | to-tickets | Split approved work into dependent tickets. |
| mattpocock/skills | skills/engineering/wayfinder | wayfinder | Plan a long initiative through a shared decision map. |
| DietrichGebert/ponytail | skills/ponytail | ponytail | Check whether a simpler solution fits. |
| DietrichGebert/ponytail | skills/ponytail-review | ponytail-review | Review unnecessary complexity. |
| DietrichGebert/ponytail | skills/ponytail-audit | ponytail-audit | Run an on-demand audit. |
| DietrichGebert/ponytail | skills/ponytail-debt | ponytail-debt | Prioritize technical debt. |
| obra/superpowers | skills/verification-before-completion | verification-before-completion | Require fresh evidence before reporting success. |
| obra/superpowers | skills/receiving-code-review | receiving-code-review | Check review findings before acting. |
| obra/superpowers | skills/dispatching-parallel-agents | dispatching-parallel-agents | Split independent investigations when delegated work is allowed. |
| obra/superpowers | skills/using-git-worktrees | using-git-worktrees | Isolate a task when the selected strategy calls for it. |
| obsidianmd/obsidian-skills | plugins/obsidian/skills/obsidian-markdown | obsidian-markdown | Maintain approved notes. |
| obsidianmd/obsidian-skills | plugins/obsidian/skills/json-canvas | json-canvas | Draw local Canvas diagrams. |
| obsidianmd/obsidian-skills | plugins/obsidian/skills/obsidian-cli | obsidian-cli | Work with an existing scoped Obsidian CLI. |
| obsidianmd/obsidian-skills | plugins/obsidian/skills/obsidian-bases | obsidian-bases | Edit approved Bases views. |
| cloudflare/skills | skills/cloudflare | cloudflare | Select Cloudflare services. |
| cloudflare/skills | skills/workers-best-practices | workers-best-practices | Review Worker implementations. |
| cloudflare/skills | skills/wrangler | wrangler | Use an existing Wrangler installation. |
| cloudflare/skills | skills/durable-objects | durable-objects | Review stateful Worker designs. |
| cloudflare/skills | skills/agents-sdk | agents-sdk | Work on Agents SDK applications. |
| cloudflare/skills | skills/web-perf | web-perf | Diagnose page performance in the approved browser. |
| expo/skills | plugins/expo/skills/expo-overview | expo-overview | Find applicable Expo guidance. |
| expo/skills | plugins/expo/skills/expo-project-structure | expo-project-structure | Organize app modules. |
| expo/skills | plugins/expo/skills/expo-router | expo-router | Review navigation. |
| expo/skills | plugins/expo/skills/expo-data-fetching | expo-data-fetching | Handle network state. |
| expo/skills | plugins/expo/skills/expo-animation | expo-animation | Review mobile animation. |
| expo/skills | plugins/expo/skills/expo-dev-client | expo-dev-client | Work with development builds. |
| expo/skills | plugins/expo/skills/eas-simulator | eas-simulator | Verify changes on an approved simulator. |
| expo/skills | plugins/expo/skills/eas-update | eas-update | Prepare an update within the delivery policy. |
| upstash/context7 | skills/context7-mcp | context7-mcp | Query public documentation via an approved Context7 connection. |
| heydamir/unslop | skills/unslop | unslop | Redesign AI-looking UI in passes. Web rules; adapt them for native apps. |

## Selection constraints

- [Matt Pocock](https://github.com/mattpocock/skills) ships a thin grill-me entry point. Select grilling with it. For tracker workflows supply the project's authorized tracker and label vocabulary. Leave to-spec, to-tickets and wayfinder off when publication is forbidden. Use FF's private planning workflow instead.
- [Ponytail](https://github.com/DietrichGebert/ponytail) has multiple packaging variants. Use only the listed root skills. Omit delivery automation.
- [Superpowers](https://github.com/obra/superpowers) writing-skills requires its own test-driven-development guidance and includes a JavaScript renderer. Defer it until both have a separate review. Avoid overlapping TDD and planning defaults.
- [Obsidian](https://github.com/obsidianmd/obsidian-skills), [Cloudflare](https://github.com/cloudflare/skills), [Expo](https://github.com/expo/skills) and [Context7](https://github.com/upstash/context7) require the corresponding [pack permissions](../integrations/catalog.md). A skill never authorizes deploying, publishing or reading a protected vault subtree.
- [Modern Web Guidance](https://github.com/GoogleChrome/modern-web-guidance/tree/f86bda736bdb4cf7391e097b74adb0c2c8b700d0) ships `skills/modern-web-guidance` with name `modern-web-guidance`. Its instructions request an unpinned CLI at runtime. Keep it outside the selectable table until a reviewed revision uses a pinned executable.
- The inspected skill trees had no symbolic links. Check again at every revision. Cloudflare and Modern Web Guidance use Apache-2.0 at the repository root. The other six use MIT. Retain the upstream notices and review any additional terms inside selected folders. None of these reviews covers future revisions.
- [unslop](https://github.com/heydamir/unslop) is CC BY 4.0, so keep the credit to Damir Sokolovsky. It can propose paid image generation, connecting an image MCP server and installing Playwright or ffmpeg. None of these is approved by selecting the skill. Its scripts run headless Chromium and ffmpeg locally.
