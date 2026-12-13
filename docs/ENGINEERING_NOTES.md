# Engineering notes

## Inventory correctness

Booking uses a conditional SQL update that decrements only when the requested quantity is still available and the event start time is in the future. The booking record is committed in the same database transaction. This is safer than checking a Python object and later decrementing it, because concurrent requests can otherwise both pass a stale availability check.

## Cancellation invariants

A booking may transition only from `confirmed` to `cancelled`, only by its owner, and only before the associated event starts. The event inventory is restored in the same transaction. A second cancellation is rejected, preventing double restoration.

## Known production hardening opportunities

- Add Alembic migrations and explicit database-level integration tests against PostgreSQL.
- Add rate limiting, email verification, password reset, refresh-token rotation, audit logs, and structured observability.
- Use decimal/numeric money columns rather than binary floating-point for production financial accounting.
- Add idempotency keys for payment/booking retries and payment-provider integration if payments become in scope.
- Add pagination and server-side sorting for large event catalogues.
- Add stricter image URL validation and content security policy.
- Use `SELECT ... FOR UPDATE` or equivalent transaction strategy for multi-step inventory/cancellation flows on the selected production database, and test with concurrent requests.

These are intentionally identified as future hardening, not claimed as implemented features.
