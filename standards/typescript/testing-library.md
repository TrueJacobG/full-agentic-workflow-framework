# Testing Library

Select stable `data-testid` or `testID` values where supported. Use [userEvent](https://testing-library.com/docs/user-event/intro/) to exercise interactions and [MSW](https://mswjs.io/docs/) for network behavior. Reset handlers per test and fail on unexpected requests. Assert accessible outcomes separately.

Set up a user per test. Submit a form by interacting with its controls, wait for the pending state, then resolve the stubbed response. Check the visible result and restored keyboard focus. Repeat on rejection and assert a retry preserves the user's edits.
