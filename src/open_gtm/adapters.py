"""Connector and provider interfaces.

No production connector ships with this repository. The registry is empty on
purpose: an unavailable adapter reports ``not_configured`` instead of pretending
to succeed. Test doubles live in ``tests/`` and are never registered here.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Protocol


class NotConfigured(RuntimeError):
    """Raised when an operation needs a provider that has not been set up."""

    def __init__(self, capability: str, hint: str = ""):
        self.capability = capability
        self.hint = hint
        super().__init__(f"not_configured: no provider for '{capability}'. {hint}".strip())


class UnsupportedOperation(RuntimeError):
    pass


class ActionAdapter(Protocol):
    """Performs one external action. Must be idempotent on ``key``: called twice
    with the same key, it must not act twice."""

    name: str

    def execute(self, key: str, action: dict) -> dict: ...


class SearchProvider(Protocol):
    name: str

    def search(self, query: str, limit: int) -> List[dict]: ...


_ACTION_ADAPTERS: Dict[str, ActionAdapter] = {}
_SEARCH_PROVIDERS: Dict[str, SearchProvider] = {}

MANUAL_HINTS = {
    "search": "Use `open-gtm research discover --from-file urls.txt`, `--sitemap URL`, "
              "or `--feed URL` instead; see docs/connectors.md to add a provider.",
    "messages": "Send it yourself and record the result with `--evidence-kind user_confirmed`; "
                "see docs/connectors.md to add a connector.",
    "scheduling": "Schedule it in the platform's own tool; see docs/connectors.md.",
    "crm_updates": "Export with `--csv` and import into your CRM; see docs/connectors.md.",
    "ad_spend": "Create the campaign in the ad platform yourself; see docs/connectors.md.",
    "creator_contracting": "Contract directly with the creator; see docs/connectors.md.",
}


def register_action_adapter(capability: str, adapter: ActionAdapter) -> None:
    _ACTION_ADAPTERS[capability] = adapter


def get_action_adapter(capability: str) -> Optional[ActionAdapter]:
    return _ACTION_ADAPTERS.get(capability)


def register_search_provider(provider: SearchProvider) -> None:
    _SEARCH_PROVIDERS[provider.name] = provider


def get_search_provider(name: Optional[str] = None) -> SearchProvider:
    if name and name in _SEARCH_PROVIDERS:
        return _SEARCH_PROVIDERS[name]
    if not name and _SEARCH_PROVIDERS:
        return next(iter(_SEARCH_PROVIDERS.values()))
    raise NotConfigured("search", MANUAL_HINTS["search"])


def integration_status() -> dict:
    """Honest report of what is live. Used by README/status output."""
    return {
        "action_adapters": sorted(_ACTION_ADAPTERS) or [],
        "search_providers": sorted(_SEARCH_PROVIDERS) or [],
        "note": "No production connectors are bundled; everything external is manual or "
                "import-based until you register an adapter.",
    }
