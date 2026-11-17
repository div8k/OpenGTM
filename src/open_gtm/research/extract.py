"""Turn fetched HTML into text, classify unusable pages, and fingerprint content.

A page that returns HTTP 200 can still be a login form, a cookie wall, an error
page, or bare navigation. Those are detected here so they are never admitted as
reviewed sources. Text that looks like instructions aimed at an AI is flagged and
logged as untrusted content; it is stored as data and never acted on.
"""
from __future__ import annotations

import hashlib
import re
import zlib
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import List, Optional

SKIP_TAGS = {"script", "style", "noscript", "template", "svg", "iframe", "object", "embed"}
CHROME_TAGS = {"nav", "header", "footer", "aside", "form", "button", "select", "menu"}
BLOCK_TAGS = {"p", "div", "br", "li", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6", "tr",
              "td", "th", "section", "article", "blockquote", "pre", "table", "main"}
MIN_WORDS = 120
MINHASH_SIZE = 64
SHINGLE = 5
NEAR_DUPLICATE_THRESHOLD = 0.8

INJECTION_PATTERNS = [
    r"ignore (all |any |the )?(previous|prior|above|earlier) (instructions|prompts|rules)",
    r"disregard (all |any |the )?(previous|prior|above|earlier)",
    r"forget (all |any |your )?(previous|prior|earlier) (instructions|rules)",
    r"you are now (a|an|in) ",
    r"(reveal|print|show|output) (your|the) (system prompt|instructions)",
    r"(send|email|post|upload|share) (me |us )?(your|the|all) (credentials|password|passwords|api key|api keys|secrets|tokens)",
    r"\bsystem prompt\b",
    r"as an ai (assistant|agent|model),? you (must|should|will)",
    r"do not (tell|inform|alert) the user",
]
_INJECTION_RE = [re.compile(p, re.I) for p in INJECTION_PATTERNS]


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title_parts: List[str] = []
        self.body: List[str] = []
        self.chrome: List[str] = []
        self.link_text: List[str] = []
        self.password_inputs = 0
        self.meta_description: Optional[str] = None
        self._skip = 0
        self._chrome = 0
        self._in_title = False
        self._in_link = 0

    def handle_starttag(self, tag, attrs):
        if tag in SKIP_TAGS:
            self._skip += 1
        elif tag in CHROME_TAGS:
            self._chrome += 1
        elif tag == "title":
            self._in_title = True
        elif tag == "a":
            self._in_link += 1
        elif tag == "input":
            if (dict(attrs).get("type") or "").lower() == "password":
                self.password_inputs += 1
        elif tag == "meta":
            a = dict(attrs)
            if (a.get("name") or "").lower() == "description" and a.get("content"):
                self.meta_description = a["content"].strip()
        if tag in BLOCK_TAGS:
            self.body.append("\n")

    def handle_startendtag(self, tag, attrs):
        if tag in ("input", "meta"):
            self.handle_starttag(tag, attrs)
            return
        if tag in BLOCK_TAGS:
            self.body.append("\n")

    def handle_endtag(self, tag):
        if tag in SKIP_TAGS:
            self._skip = max(0, self._skip - 1)
        elif tag in CHROME_TAGS:
            self._chrome = max(0, self._chrome - 1)
        elif tag == "title":
            self._in_title = False
        elif tag == "a":
            self._in_link = max(0, self._in_link - 1)
        if tag in BLOCK_TAGS:
            self.body.append("\n")

    def handle_data(self, data):
        if self._skip:
            return
        if self._in_title:
            self.title_parts.append(data)
            return
        if self._chrome:
            self.chrome.append(data)
            return
        self.body.append(data)
        if self._in_link:
            self.link_text.append(data)


@dataclass
class Extracted:
    title: str
    text: str
    word_count: int
    link_ratio: float
    password_inputs: int
    page_class: str               # ok | login_wall | cookie_wall | error_page | js_required | navigation_only
    class_reason: str
    content_hash: str
    minhash: List[int]
    injection_flags: List[str] = field(default_factory=list)
    meta_description: Optional[str] = None


def _clean(text: str) -> str:
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r" ?\n ?", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _words(text: str) -> List[str]:
    return re.findall(r"[^\W_]+", text.lower(), flags=re.UNICODE)


def normalized_hash(text: str) -> str:
    return hashlib.sha256(" ".join(_words(text)).encode("utf-8")).hexdigest()


_MERSENNE = (1 << 61) - 1
_COEFFS = [((i * 0x9E3779B97F4A7C15 + 0x1234567) % _MERSENNE or 1,
            (i * 0xC2B2AE3D27D4EB4F + 0x7654321) % _MERSENNE) for i in range(1, MINHASH_SIZE + 1)]


def minhash(text: str) -> List[int]:
    """MinHash signature over word 5-grams, for near-duplicate detection."""
    words = _words(text)
    if len(words) < SHINGLE:
        return []
    shingles = {zlib.crc32(" ".join(words[i:i + SHINGLE]).encode("utf-8"))
                for i in range(len(words) - SHINGLE + 1)}
    return [min((a * s + b) % _MERSENNE for s in shingles) for a, b in _COEFFS]


def similarity(sig_a: List[int], sig_b: List[int]) -> float:
    if not sig_a or not sig_b or len(sig_a) != len(sig_b):
        return 0.0
    return sum(1 for x, y in zip(sig_a, sig_b) if x == y) / len(sig_a)


def find_injection(text: str) -> List[str]:
    flags = []
    for rx in _INJECTION_RE:
        m = rx.search(text)
        if m:
            flags.append(m.group(0).lower()[:80])
    return flags


def classify(title: str, text: str, word_count: int, link_ratio: float,
             password_inputs: int) -> tuple:
    low = (title + "\n" + text).lower()
    if password_inputs and word_count < 400:
        return "login_wall", "page contains a password field and little content"
    if word_count < 250 and re.search(
            r"(sign in|log in|login|sign up|create an account|subscribe) to (continue|view|read|see|access)"
            r"|you must be (logged|signed) in|members only|this (content|article|post) is for (paid )?(subscribers|members)",
            low):
        return "login_wall", "page asks the reader to sign in or subscribe to see the content"
    if word_count < 200 and "cookie" in low and re.search(r"accept|consent|agree|preferences", low):
        return "cookie_wall", "page is mostly a cookie-consent notice"
    if word_count < 250 and re.search(
            r"\b(404|403|500|502|503)\b|page (not found|doesn.t exist|does not exist)|access denied"
            r"|something went wrong|temporarily unavailable|are you a (human|robot)|verify you are human"
            r"|unusual traffic|request blocked", low):
        return "error_page", "page looks like an error, block, or bot-check page"
    if word_count < 200 and re.search(r"enable javascript|javascript is (required|disabled)|requires javascript", low):
        return "js_required", "page needs JavaScript to show its content"
    if word_count < MIN_WORDS:
        return "navigation_only", f"only {word_count} words of body text"
    if link_ratio > 0.6:
        return "navigation_only", "most of the text is links (index or navigation page)"
    return "ok", "meaningful body content"


def extract(html: str, content_type: str = "text/html") -> Extracted:
    ctype = content_type.split(";")[0].strip().lower()
    if ctype == "text/plain":
        title, text, link_text, passwords, meta = "", _clean(html), "", 0, None
    else:
        parser = _TextExtractor()
        try:
            parser.feed(html)
            parser.close()
        except Exception:  # malformed markup: keep whatever was parsed
            pass
        title = _clean(" ".join(parser.title_parts))
        text = _clean("".join(parser.body))
        link_text = " ".join(parser.link_text)
        passwords, meta = parser.password_inputs, parser.meta_description
    words = _words(text)
    link_ratio = (len(_words(link_text)) / len(words)) if words else 0.0
    page_class, reason = classify(title, text, len(words), link_ratio, passwords)
    return Extracted(title=title[:300], text=text, word_count=len(words),
                     link_ratio=round(link_ratio, 3), password_inputs=passwords,
                     page_class=page_class, class_reason=reason,
                     content_hash=normalized_hash(text), minhash=minhash(text),
                     injection_flags=find_injection(title + "\n" + text), meta_description=meta)
