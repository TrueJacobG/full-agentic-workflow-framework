# Rails

Keep controllers focused on request handling. Put invariants on the responsible model and extract a service object for multi-step operations. Validate authorization and permitted fields. Check query counts and transaction scope. Use [Rails integration tests and Minitest](https://guides.rubyonrails.org/testing.html) or existing [RSpec](https://rspec.info/) request specs for visible behavior.

Scope reads to the authorized owner before looking up an ID. Use [eager loading](https://guides.rubyonrails.org/active_record_querying.html) for associations traversed by serializers and verify the query count with multiple records. Enforce uniqueness in the database. Keep irreversible external actions out of the transaction. Test [commit callbacks](https://guides.rubyonrails.org/active_record_callbacks.html) or the existing job handoff on both success and rollback.

For RSpec, name the observable behavior, keep fixtures local and create only records the example needs. Cover validation failure, a different owner's record and repeated submission in request specs.

For a write endpoint exercise the actual route with permitted and unexpected attributes. Assert the response and reloaded record. Check that a rejected request leaves related records unchanged. Keep jobs safe to retry. Verify a second delivery has no duplicate effect, including when a previous attempt persisted part of its work.
