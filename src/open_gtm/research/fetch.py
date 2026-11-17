"""Bounded, redirect-checked HTTP fetching (standard library only).

Limits: http(s) only, public addresses only (re-checked on every redirect), a
timeout, a maximum response size, and an allow-list of content types. Nothing
fetched is executed.

Known limitation: the address check and the connection are separate DNS lookups,
so a hostile DNS server could answer differently the second time (DNS rebinding).
Run ingestion on a machine without access to sensitive internal services.
"""
from __future__ import annotations

import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Callable, List, Optional
from urllib.parse import urljoin

from .urls import Resolver, check_url

USER_AGENT = "open-gtm-research/0.1 (open-source research tool)"
ALLOWED_TYPES = ("text/html", "application/xhtml+xml", "text/plain", "application/xml",
                 "text/xml", "application/rss+xml", "application/atom+xml")
DEFAULT_MAX_BYTES = 2_000_000
DEFAULT_TIMEOUT = 15
DEFAULT_MAX_REDIRECTS = 5


@dataclass
class FetchResult:
    url: str
    final_url: str = ""
    status: Optional[int] = None
    content_type: str = ""
    body: bytes = b""
    redirects: List[str] = field(default_factory=list)
    error: Optional[str] = None      # machine-readable reason when the fetch is unusable
    requests_made: int = 0

    @property
    def ok(self) -> bool:
        return self.error is None and self.status == 200

    def text(self) -> str:
        charset = "utf-8"
        if "charset=" in self.content_type.lower():
            charset = self.content_type.lower().split("charset=")[-1].split(";")[0].strip() or "utf-8"
        try:
            return self.body.decode(charset, errors="replace")
        except LookupError:
            return self.body.decode("utf-8", errors="replace")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


Fetcher = Callable[[str], FetchResult]


def fetch(url: str, *, timeout: int = DEFAULT_TIMEOUT, max_bytes: int = DEFAULT_MAX_BYTES,
          max_redirects: int = DEFAULT_MAX_REDIRECTS, allowed_types=ALLOWED_TYPES,
          resolver: Optional[Resolver] = None) -> FetchResult:
    result = FetchResult(url=url, final_url=url)
    opener = urllib.request.build_opener(_NoRedirect)
    current = url
    for _hop in range(max_redirects + 1):
        ok, reason = check_url(current, resolver)
        if not ok:
            result.error = f"unsafe_url: {reason}"
            return result
        request = urllib.request.Request(current, headers={
            "User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml,text/plain,application/xml;q=0.9"})
        result.requests_made += 1
        try:
            response = opener.open(request, timeout=timeout)
        except urllib.error.HTTPError as exc:
            if exc.code in (301, 302, 303, 307, 308):
                location = exc.headers.get("Location")
                if not location:
                    result.status, result.error = exc.code, "redirect_without_location"
                    return result
                current = urljoin(current, location)
                result.redirects.append(current)
                continue
            result.status, result.final_url = exc.code, current
            result.error = f"http_{exc.code}"
            return result
        except Exception as exc:  # network errors, timeouts, TLS failures
            reason = getattr(exc, "reason", exc)
            if "CERTIFICATE_VERIFY_FAILED" in str(reason):
                result.error = ("network_error: ssl_certificate_verify_failed (Python has no trusted "
                                "certificate bundle; see docs/research.md, Troubleshooting)")
            else:
                result.error = f"network_error: {type(reason).__name__}"
            return result
        with response:
            result.status = response.status
            result.final_url = current
            result.content_type = response.headers.get("Content-Type", "")
            ctype = result.content_type.split(";")[0].strip().lower()
            if ctype not in allowed_types:
                result.error = f"content_type_not_allowed: {ctype or 'missing'}"
                return result
            declared = response.headers.get("Content-Length")
            if declared and declared.isdigit() and int(declared) > max_bytes:
                result.error = "too_large"
                return result
            body = response.read(max_bytes + 1)
            if len(body) > max_bytes:
                result.error = "too_large"
                return result
            result.body = body
            return result
    result.error = "too_many_redirects"
    return result
