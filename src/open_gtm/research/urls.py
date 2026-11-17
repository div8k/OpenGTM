"""URL canonicalization and safety checks for arbitrary external links."""
from __future__ import annotations

import ipaddress
import re
import socket
from typing import Callable, Iterable, List, Optional, Tuple
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

# Known tracking parameters only. Semantic parameters (id, p, q, page, v, ...) are kept.
TRACKING_PARAMS = frozenset({
    "fbclid", "gclid", "gclsrc", "dclid", "gbraid", "wbraid", "msclkid", "mc_cid", "mc_eid",
    "igshid", "igsh", "yclid", "twclid", "ttclid", "li_fat_id", "_hsenc", "_hsmi", "hsctatracking",
    "mkt_tok", "oly_anon_id", "oly_enc_id", "vero_id", "vero_conv", "s_cid", "ref_src", "ref_url",
    "trk", "trkinfo", "rcm", "share_id", "si", "spm", "_ga", "_gl",
})
TRACKING_PREFIXES = ("utm_", "pk_", "hsa_")
BLOCKED_HOST_SUFFIXES = (".local", ".internal", ".localhost", ".lan", ".home", ".corp")
BLOCKED_HOSTS = frozenset({"localhost", "metadata", "metadata.google.internal", "instance-data"})

Resolver = Callable[[str], Iterable[str]]


class UnsafeURL(ValueError):
    pass


def is_tracking_param(name: str) -> bool:
    n = name.lower()
    return n in TRACKING_PARAMS or n.startswith(TRACKING_PREFIXES)


def canonicalize(url: str) -> str:
    """Canonical form used for deduplication. The original URL is stored separately.

    Lowercases scheme and host, drops default ports and fragments, removes known
    tracking parameters, sorts the remaining parameters, and trims a trailing slash
    from non-root paths.
    """
    raw = url.strip()
    parts = urlsplit(raw)
    if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
        raise UnsafeURL(f"not an http(s) URL: {url!r}")
    host = parts.hostname.lower().rstrip(".")
    if ":" in host:  # IPv6 literal
        host = f"[{host}]"
    port = parts.port
    scheme = parts.scheme.lower()
    netloc = host
    if port and not ((scheme == "http" and port == 80) or (scheme == "https" and port == 443)):
        netloc = f"{host}:{port}"
    path = re.sub(r"/{2,}", "/", parts.path or "/")
    if len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/")
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
             if not is_tracking_param(k)]
    query.sort()
    return urlunsplit((scheme, netloc, path or "/", urlencode(query), ""))


def default_resolver(host: str) -> List[str]:
    infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    return sorted({info[4][0] for info in infos})


def _ip_blocked(text: str) -> Optional[str]:
    try:
        ip = ipaddress.ip_address(text.split("%")[0])
    except ValueError:
        return "unparseable address"
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    if (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast
            or ip.is_reserved or ip.is_unspecified or not ip.is_global):
        return f"non-public address {ip}"
    return None


def check_url(url: str, resolver: Optional[Resolver] = None) -> Tuple[bool, str]:
    """Return (ok, reason). Blocks non-http(s), credentials in the URL, internal
    hostnames, and any host that resolves to a private, loopback, link-local
    (including cloud metadata), or otherwise non-public address."""
    try:
        parts = urlsplit(url.strip())
    except ValueError:
        return False, "malformed URL"
    if parts.scheme.lower() not in ("http", "https"):
        return False, f"scheme '{parts.scheme}' not allowed"
    if parts.username or parts.password:
        return False, "credentials in URL not allowed"
    host = (parts.hostname or "").lower().rstrip(".")
    if not host:
        return False, "no host"
    try:
        port = parts.port
    except ValueError:
        return False, "invalid port"
    if port not in (None, 80, 443, 8080, 8443):
        return False, f"port {port} not allowed"
    if host in BLOCKED_HOSTS or host.endswith(BLOCKED_HOST_SUFFIXES):
        return False, f"internal hostname '{host}'"
    try:
        ipaddress.ip_address(host)
        addresses: List[str] = [host]
    except ValueError:
        if re.fullmatch(r"[0-9.]+|0x[0-9a-f.x]+", host):
            return False, "numeric host form not allowed"
        try:
            addresses = list((resolver or default_resolver)(host))
        except (OSError, UnicodeError):
            return False, "host did not resolve"
    if not addresses:
        return False, "host did not resolve"
    for addr in addresses:
        reason = _ip_blocked(addr)
        if reason:
            return False, reason
    return True, "ok"


def safe_filename(text: str, max_len: int = 80) -> str:
    """A filename with no path separators, dots-only names, or control characters."""
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", text).strip("._")
    return (name[:max_len].strip("._")) or "file"
