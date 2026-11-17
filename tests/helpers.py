"""Shared test fixtures. Everything here is synthetic. The fakes in this file are
test doubles only and are never registered as production integrations."""
from __future__ import annotations

import os
import shutil
import tempfile
import unittest
from pathlib import Path

from open_gtm.research.fetch import FetchResult

REPO = Path(__file__).resolve().parents[1]

ARTICLE = ("<html><head><title>{title}</title></head><body><nav><a href='/'>Home</a></nav>"
           "<article><h1>{title}</h1>{body}</article><footer>Footer</footer></body></html>")


def article(title: str, words: int = 300, seed: str = "growth") -> str:
    vocab = ("customers bakery outreach creators pipeline offer local weekend preorder conversion "
             "activation retention founder segment campaign measurement experiment").split()
    text = " ".join(f"{seed}{i % 7} {vocab[(i * 7) % len(vocab)]}" for i in range(words))
    return ARTICLE.format(title=title, body=f"<p>{text}</p>")


class TempHome(unittest.TestCase):
    """Runs each test with a private, empty OPEN_GTM_HOME."""

    def setUp(self) -> None:
        self._tmp = tempfile.mkdtemp(prefix="opengtm-test-")
        self.home = Path(self._tmp)
        self._old = os.environ.get("OPEN_GTM_HOME")
        os.environ["OPEN_GTM_HOME"] = self._tmp

    def tearDown(self) -> None:
        if self._old is None:
            os.environ.pop("OPEN_GTM_HOME", None)
        else:
            os.environ["OPEN_GTM_HOME"] = self._old
        shutil.rmtree(self._tmp, ignore_errors=True)


class FakeWeb:
    """In-memory web for the research pipeline. Not a production fetcher."""

    def __init__(self, pages: dict, robots: dict = None):
        self.pages = pages          # url -> (status, content_type, body) or FetchResult
        self.robots = robots or {}  # base -> robots.txt text
        self.calls = []

    def __call__(self, url: str) -> FetchResult:
        self.calls.append(url)
        if url.endswith("/robots.txt"):
            base = url[: -len("/robots.txt")]
            if base in self.robots:
                return FetchResult(url=url, final_url=url, status=200, content_type="text/plain",
                                   body=self.robots[base].encode(), requests_made=1)
            return FetchResult(url=url, final_url=url, status=404, error="http_404", requests_made=1)
        page = self.pages.get(url)
        if page is None:
            return FetchResult(url=url, final_url=url, status=404, error="http_404", requests_made=1)
        if isinstance(page, FetchResult):
            return page
        status, ctype, body = page
        error = None if status == 200 else f"http_{status}"
        return FetchResult(url=url, final_url=url, status=status, content_type=ctype,
                           body=body.encode(), error=error, requests_made=1)


class RecordingAdapter:
    """Test double for a sending connector: records calls, sends nothing."""

    name = "test-recorder"

    def __init__(self, fail: bool = False):
        self.calls = []
        self.fail = fail

    def execute(self, key, action):
        self.calls.append(key)
        if self.fail:
            raise ConnectionError("simulated failure")
        return {"receipt": f"r-{len(self.calls)}"}


class CrashingAdapter:
    """Simulates a process dying mid-send: the outcome is unknown."""

    name = "test-crash"

    def execute(self, key, action):
        raise KeyboardInterrupt
