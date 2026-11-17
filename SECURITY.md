# Security

## Reporting

Please report vulnerabilities privately through GitHub's "Report a vulnerability"
(Security advisories) on this repository. Do not open a public issue for a
security problem. Expect an acknowledgement within a week.

## What the toolkit protects against

The research pipeline fetches arbitrary external links, so:

- **Untrusted content.** Fetched pages are data. They are never executed, and
  instructions inside them are never followed. Text that looks like instructions
  aimed at an AI is flagged and logged (`untrusted_instructions_flagged`).
- **Unsafe URLs.** Only `http`/`https`. Hosts that resolve to private, loopback,
  link-local (including cloud metadata such as `169.254.169.254`), multicast, or
  reserved addresses are refused, as are internal hostnames, credentials in URLs,
  unusual ports, and numeric host tricks. Every redirect hop is re-checked.
- **Resource limits.** Timeouts, a maximum response size (2 MB default), an
  allow-list of content types, a redirect limit, request/source/runtime caps, and
  per-host rate limiting. `robots.txt` is respected.
- **Filenames and archives.** Generated filenames are sanitized; the skill ZIP is
  checked for path traversal, absolute paths, and symbolic links.
- **Secrets.** No secrets in logs or Git. `scripts/check_secrets.py` runs in CI.
  Packaging fails if a `.env` file, private business state, or a likely secret is
  inside the skill folder.

### Known limitation

The address check and the actual connection use separate DNS lookups, so a
hostile DNS server could in principle answer differently the second time (DNS
rebinding). Run ingestion on a machine that does not have access to sensitive
internal services.

## External actions

Default authority is draft-only. External actions run only through
`execute_action`, which enforces the saved scope, expiry, revocation, spend and
volume caps, idempotency, and an append-only audit log. No sending connector is
bundled.
