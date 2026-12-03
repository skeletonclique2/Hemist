"""Offline tests for formats, rendering, images and publishing adapters."""

import asyncio
import io
import os
import sys
import tempfile
import zipfile
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import Image

from app.agents.writer import WriterAgent
from app.core.formats import FORMATS, get_format
from app.media import build_media, resolve_media_path
from app.media import stock as stock_module
from app.media.headers import render_header_card
from app.publishing.render import (
    build_export_zip, extract_title, split_sources, to_html, to_linkedin_text, to_medium_markdown,
)
from app.social_media import medium_publisher as medium_module
from app.social_media.linkedin_publisher import LinkedInError, LinkedInPublisher, escape_little_text
from app.workers import publisher_worker

ARTICLE = """# Why Local Validation Decides Clinical AI

Hospitals now test clinical AI against real workflows [S1]. Results differ by site [S2].

## What The Evidence Shows

Models trained elsewhere can drift on local data [S3]. Teams that monitor after launch catch it early [S1].

## What To Do Next

Define success measures up front and keep clinicians in the loop [S2].

## Sources

- [S1] [Source one](https://example.org/one)
- [S2] [Source two](https://example.org/two)
- [S3] [Source three](https://example.org/three)
"""


def words(n: int) -> str:
    return " ".join(["evidence"] * n)


def test_formats() -> None:
    assert set(FORMATS) == {"article", "essay", "linkedin_post", "newsletter"}
    assert get_format("unknown").key == "article"
    sources = [{"content": "x" * 200}] * 3

    writer = WriterAgent("format-writer")
    writer.content_format = get_format("linkedin_post")
    post = f"# Headline\n\n{words(120)} [S1] and [S2]."
    writer._validate_researched_draft(post, sources)  # passes: 1 heading, 2 citations

    writer.content_format = get_format("article")
    try:
        writer._validate_researched_draft(post, sources)
        raise AssertionError("article with one heading should fail")
    except RuntimeError as exc:
        assert "heading" in str(exc) or "citations" in str(exc) or "too little" in str(exc)

    prompt = writer._create_content_generation_prompt(
        "topic", {"target_length": 1400, "sections": []}, {"sources": [], "insights": []}, "professional")
    assert "Format: article" in prompt


def test_render() -> None:
    assert extract_title(ARTICLE) == "Why Local Validation Decides Clinical AI"
    body, sources = split_sources(ARTICLE)
    assert "## Sources" not in body and [s["id"] for s in sources] == ["S1", "S2", "S3"]

    teaser = to_linkedin_text(ARTICLE, "article", canonical_url="https://medium.com/p/abc")
    assert "[S1]" not in teaser and "Read the full piece: https://medium.com/p/abc" in teaser
    assert "Sources:" in teaser and len(teaser) <= 3000
    long_post = to_linkedin_text("# T\n\n" + words(1000) + " [S1]\n\n## Sources\n\n- [S1] [a](https://a.org)", "linkedin_post")
    assert len(long_post) <= 3000 and long_post.endswith("https://a.org")

    medium = to_medium_markdown(ARTICLE, "https://cdn.example/cover.png", "Photo credit")
    lines = medium.splitlines()
    assert lines[0].startswith("# ") and lines[2].startswith("![Photo credit](https://cdn.example/cover.png)")

    page = to_html("# T\n\n<script>alert(1)</script> [bad](javascript:alert(1)) [ok](https://ok.org)", "T")
    assert "<script>" not in page and "javascript:" not in page and 'href="https://ok.org"' in page

    bundle = zipfile.ZipFile(io.BytesIO(build_export_zip(ARTICLE, "T", "article", b"png", [
        {"attribution": "Photo by X, CC BY 4.0", "url": "https://img", "landing_url": "https://page"}])))
    assert set(bundle.namelist()) == {"article.md", "article.html", "linkedin.txt", "images/cover.png", "IMAGE_CREDITS.txt"}
    assert "Photo by X" in bundle.read("IMAGE_CREDITS.txt").decode()


def test_images() -> None:
    image = Image.open(io.BytesIO(render_header_card("A very long title " * 8, "essay", "Author · Role")))
    assert image.size == (1600, 900)

    def fake_get(url, params=None, headers=None, timeout=None):
        assert params["license_type"] == "commercial"
        return SimpleNamespace(raise_for_status=lambda: None, json=lambda: {"results": [
            {"url": "https://img/1.jpg", "title": "Servers", "attribution": "Servers by A, CC BY", "license": "by",
             "license_version": "4.0", "foreign_landing_url": "https://page/1"},
            {"url": "http://insecure/2.jpg", "title": "Skip me"},
        ]})
    stock_module.requests.get, original = fake_get, stock_module.requests.get
    try:
        found = stock_module.search_stock_images("data center servers")
        assert [i["url"] for i in found] == ["https://img/1.jpg"] and found[0]["license"] == "by 4.0"
        assert stock_module.search_stock_images("   ") == []
        stock_module.requests.get = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("down"))
        assert stock_module.search_stock_images("servers") == []
    finally:
        stock_module.requests.get = original

    with tempfile.TemporaryDirectory() as root:
        os.environ["MEDIA_ROOT"] = root
        media = build_media("job-1", ARTICLE, "topic", "article", "Author")
        assert [m["artifact_type"] for m in media] == ["cover_image"]  # no stock without keywords
        assert resolve_media_path(media[0]["content"]) is not None
        assert resolve_media_path("../../etc/passwd") is None


class FakeResponse:
    def __init__(self, status=200, payload=None, headers=None, text=""):
        self.status_code, self._payload, self.headers, self.text = status, payload or {}, headers or {}, text

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self):
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append(("GET", url, kwargs))
        return FakeResponse(payload={"sub": "abc123"})

    def post(self, url, **kwargs):
        self.calls.append(("POST", url, kwargs))
        if "initializeUpload" in url:
            return FakeResponse(payload={"value": {"uploadUrl": "https://upload", "image": "urn:li:image:9"}})
        return FakeResponse(201, headers={"x-restli-id": "urn:li:share:7"})

    def put(self, url, **kwargs):
        self.calls.append(("PUT", url, kwargs))
        return FakeResponse(201)


def test_linkedin() -> None:
    assert escape_little_text("Hi (team) #ai @me") == "Hi \\(team\\) \\#ai \\@me"
    os.environ.pop("LINKEDIN_AUTHOR_URN", None)
    os.environ["LINKEDIN_ACCESS_TOKEN"] = "test-token"
    session = FakeSession()
    result = LinkedInPublisher(http=session).publish("Hello (world)", image_bytes=b"png", image_title="T")
    assert result["url"] == "https://www.linkedin.com/feed/update/urn:li:share:7/"
    post = [c for c in session.calls if c[1].endswith("/rest/posts")][0][2]
    assert post["json"]["author"] == "urn:li:person:abc123"
    assert post["json"]["commentary"] == "Hello \\(world\\)"
    assert post["json"]["content"]["media"]["id"] == "urn:li:image:9"
    assert post["headers"]["LinkedIn-Version"] and post["headers"]["X-Restli-Protocol-Version"] == "2.0.0"

    failing = FakeSession()
    failing.post = lambda url, **k: FakeResponse(403, text="ACCESS_DENIED")
    try:
        LinkedInPublisher(http=failing).publish("x")
        raise AssertionError("expected LinkedInError")
    except LinkedInError as exc:
        assert "403" in str(exc)
    os.environ["LINKEDIN_ACCESS_TOKEN"] = ""
    try:
        LinkedInPublisher(http=FakeSession()).publish("x")
        raise AssertionError("expected missing-token error")
    except LinkedInError as exc:
        assert "not configured" in str(exc)


def test_medium_and_cover_choice() -> None:
    os.environ.pop("MEDIUM_ACCESS_TOKEN", None)
    piece = {"title": "T", "content": ARTICLE, "tags": ["ai"], "content_format": "article"}
    try:
        publisher_worker.publish_to_medium(piece, None, "draft")
        raise AssertionError("expected missing-token error")
    except RuntimeError as exc:
        assert "MEDIUM_ACCESS_TOKEN" in str(exc)

    os.environ["MEDIUM_ACCESS_TOKEN"] = "test-token"
    sent = {}

    def fake_post(url, **kwargs):
        if url.endswith("/images"):
            return FakeResponse(201, payload={"data": {"url": "https://cdn-images.medium.com/cover.png"}})
        sent.update(kwargs["json"])
        return FakeResponse(201, payload={"data": {"url": "https://medium.com/p/1", "id": "1"}})

    original_post, original_get = medium_module.requests.post, medium_module.requests.get
    medium_module.requests.post = fake_post
    medium_module.requests.get = lambda url, **k: FakeResponse(200, payload={"data": {"id": "user-1"}})
    try:
        result = publisher_worker.publish_to_medium(piece, {"bytes": b"png", "caption": ""}, "draft")
    finally:
        medium_module.requests.post, medium_module.requests.get = original_post, original_get
        os.environ.pop("MEDIUM_ACCESS_TOKEN", None)
    assert result["success"] and sent["publishStatus"] == "draft" and sent["tags"] == ["ai"]
    assert "![Cover image](https://cdn-images.medium.com/cover.png)" in sent["content"]

    def artifact(kind, content, meta):
        return SimpleNamespace(artifact_type=kind, content=content, artifact_metadata=meta)
    stock = artifact("stock_image", "https://img/1.jpg", {"index": 1, "attribution": "By A"})
    assert publisher_worker.choose_cover("none", [stock]) is None
    assert publisher_worker.choose_cover("stock:1", [stock]) == {"url": "https://img/1.jpg", "caption": "By A"}
    try:
        publisher_worker.choose_cover("stock:2", [stock])
        raise AssertionError("expected missing stock error")
    except ValueError:
        pass


if __name__ == "__main__":
    test_formats()
    test_render()
    test_images()
    test_linkedin()
    test_medium_and_cover_choice()
    print("media and publishing test: PASS")
