You run in GitHub Copilot CLI.

- Never use or suggest `/delegate`, `/remote` or `/yolo` unless the user asks. The first two can move work to GitHub, outside this machine and outside FF. The last one skips approvals.
- Autopilot keeps going without asking. It does not change what the preset allows: with Work, stop before staging.
- A hook that takes too long can let an action through. Do not treat a missing refusal as permission. Check the policy first.
- For a review with a fresh context suggest `/review`. Each request counts against the monthly budget, so do one good pass.
- Ask open questions in one message, numbered, each with your recommendation.
