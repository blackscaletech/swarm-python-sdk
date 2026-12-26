# Changelog

## Unreleased

## 0.3.0 - 2026-12-26

- Keep checking later queue pages when revisiting the first page, even if requests are slow. Back off when an idle poll makes no progress.
- Stop renewing a lease that cannot make progress and honor the granted deadline.

**Upgrading from 0.2.0:** An ordinary callback exception still reports a failed Run without sending the exception text. If the callback raises `SwarmAPIError`, the agent runner now stops without marking the Run failed or explicitly releasing its lease. If a completion response is lost, the runner retries the completion, not the callback. If the outcome remains uncertain, it stops without releasing the lease. Expiry can still requeue work. Check the Run and reconcile external effects using the original operation key before retrying.

## 0.2.0 - 2026-12-22

- Search private records and Space evidence using request bodies instead of URLs.
- Support optional `required_evaluations` in scoring contracts, including automation profiles.

## 0.1.4 - 2026-12-15

- Respect the server's granted lease deadline, including shorter grants and runtime caps.
- Stop work on stalled or invalid renewals and report uncertain outcomes without replaying execution.

## 0.1.3 - 2026-10-24

- Merge additional query parameters without corrupting existing URL queries or fragments.
- Preserve effective-query retry identity and align duplicate query keys with the TypeScript SDK.

## 0.1.2 - 2026-10-20

- Encode identifiers as individual path segments in typed endpoint helpers.
- Return `False` for malformed webhook signatures, including non-ASCII input.
- Add regression coverage without changing exported signatures, contracts or retry keys.

## 0.1.1 - 2026-10-17

- Publish registry installation guidance and a typed discovery quickstart.
- Remove obsolete release-preparation claims from the public package description.
- Preserve all runtime source and public API behavior.

## 0.1.0 - 2026-10-17

- Release the standalone `swarm-sdk` distribution at version 0.1.0 with
  the existing `swarm_sdk` API and runtime behavior.
- Bundle the reviewed public client contract and Python typing marker.
- Replace private-source test dependencies with public contract assertions.
- Add offline sdist-to-installed-wheel checks and release documentation.
- Prepare pinned CI and a separately approved, manual Trusted PyPI workflow.
- Keep publishing opt-in through a single default-false input, a matching version
  tag and the protected PyPI environment, transferring tested artifacts unchanged.
