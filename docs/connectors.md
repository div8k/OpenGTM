# Connectors

**No production connector ships with OpenGTM.** Every external capability is
manual or import-based until you add one. `open-gtm status` shows what is
registered (nothing, by default). An unavailable capability returns
`not_configured`; it never pretends to succeed.

| Capability | Without a connector |
| --- | --- |
| Search discovery | `research discover --from-file`, `--sitemap`, `--feed` |
| Creator discovery | Search by hand or in a marketplace, then `creators import` a CSV |
| Messages | Send yourself, then record it: `creator-state move ... --evidence-kind user_confirmed` |
| CRM updates | Export JSON/CSV and import into your CRM |
| Scheduling posts | Use the platform's own scheduler |
| Ad spend, contracting | Do it in the platform or directly |

## Adding a connector

Implement the `ActionAdapter` or `SearchProvider` protocol in
`src/open_gtm/adapters.py` and register it at start-up:

```python
from open_gtm.adapters import register_action_adapter

class MyMailer:
    name = "my-mailer"
    def execute(self, key: str, action: dict) -> dict:
        # Must be idempotent on `key`: if this key was already sent, return the
        # earlier receipt instead of sending again.
        # Raise an exception on a definite failure.
        return {"message_id": "..."}

register_action_adapter("messages", MyMailer())
```

Requirements for any connector that sends or spends:

- documented account authorization from the owner,
- the intended audience and approved content (or a content policy),
- volume limits, suppression lists, and opt-out handling,
- the platform's current rules and the sender's and recipients' legal
  requirements, checked at the time of setup,
- no secrets in logs; credentials from the environment or a secret store, never
  from Git.

Unit-test doubles live in `tests/helpers.py` and must never be registered in
production code.
