# Ruby

Match the pinned [Ruby](https://docs.ruby-lang.org/en/master/) version. Prefer frozen string literals, small public methods and explicit inputs. Avoid changing global classes. Rescue specific exceptions near recovery and preserve actionable context. Respect [RuboCop](https://rubocop.org/) settings.

Prefer `# frozen_string_literal: true` on new files where compatible. Name predicates with `?`. Reserve bang variants for meaningful differences from a safer counterpart. Accept keyword arguments for easily confused inputs. Make a service's public entry point small and return a clear outcome. Keep globals, implicit network calls and data writes out of initializers.

Distinguish a missing key from an explicit nil. Use `options.fetch(:limit, 25)` when omission has a default and `options.fetch(:id)` for a required key. Use safe navigation only when a missing receiver is expected. Avoid swallowing a broken invariant through chained nil checks.

Give a plain service object one public operation such as `call(order_id:)`. Supply the repository and delivery adapter as constructor keywords. Exercise it with RSpec contexts for first execution, repeated execution and adapter failure. Check the persisted outcome and number of external effects. Run `bundle exec rspec spec/services/process_order_spec.rb` with the actual path and `bundle exec rubocop` on touched files where configured. Keep enabled cops in force.
