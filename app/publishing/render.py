"""Turn a finished Markdown piece into the shapes each destination needs.

All functions here are pure (no network, no DB) so they are easy to test and
reuse from the API, the publisher worker and the export bundle.
"""

import html
import io
import re
import zipfile
from typing import Any, Dict, List, Optional, Tuple

import markdown as md_lib

CITATION_RE = re.compile(r"\s?\[S\d+\]")
SOURCE_LINE_RE = re.compile(r"^- \[S(\d+)\] \[(.*?)\]\((\S+?)\)\s*$")


def extract_title(content: str, fallback: str = "Untitled") -> str:
    """Return the first '# ' heading, or the fallback."""
    for line in content.splitlines():
        match = re.match(r"^#\s+(.+?)\s*#*\s*$", line)
        if match:
            return match.group(1).strip()
    return fallback


def split_sources(content: str) -> Tuple[str, List[Dict[str, str]]]:
    """Separate the body from the '## Sources' list the coordinator appends."""
    parts = re.split(r"\n## Sources\s*\n", content, maxsplit=1)
    body = parts[0].rstrip()
    sources = []
    if len(parts) == 2:
        for line in parts[1].splitlines():
            match = SOURCE_LINE_RE.match(line.strip())
            if match:
                sources.append({"id": f"S{match.group(1)}", "title": match.group(2), "url": match.group(3)})
    return body, sources


def _body_without_title(body: str) -> str:
    lines = body.splitlines()
    for index, line in enumerate(lines):
        if re.match(r"^#\s+", line):
            return "\n".join(lines[:index] + lines[index + 1:]).strip()
    return body.strip()


def _plain_text(markdown_text: str) -> str:
    """Strip Markdown syntax for plain-text destinations."""
    text = CITATION_RE.sub("", markdown_text)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)              # images
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", text)         # links -> text
    text = re.sub(r"^#{1,6}\s+", "", text, flags=re.MULTILINE)      # headings
    text = re.sub(r"(\*\*|__|\*|_|`)", "", text)                    # emphasis/code
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def to_linkedin_text(content: str, content_format: str, canonical_url: Optional[str] = None,
                     limit: int = 3000) -> str:
    """Plain-text LinkedIn commentary: full post, or a teaser for long formats."""
    body, sources = split_sources(content)
    title = extract_title(body, "")
    text_body = _body_without_title(body)
    if content_format == "linkedin_post":
        text = _plain_text(text_body)
    else:
        paragraphs = [p for p in re.split(r"\n\s*\n", text_body) if p.strip() and not p.lstrip().startswith("#")]
        teaser = "\n\n".join(_plain_text(p) for p in paragraphs[:2])
        text = f"{title}\n\n{teaser}" if title else teaser
        if canonical_url:
            text += f"\n\nRead the full piece: {canonical_url}"
    if sources:
        source_block = "\n\nSources:\n" + "\n".join(f"- {s['url']}" for s in sources[:3])
    else:
        source_block = ""
    room = limit - len(source_block)
    if len(text) > room:
        text = text[: room - 1].rsplit(" ", 1)[0].rstrip(" ,.;:") + "…"
    return text + source_block


def to_medium_markdown(content: str, cover_url: Optional[str] = None, cover_caption: str = "") -> str:
    """Insert the cover image directly under the title for Medium."""
    if not cover_url:
        return content
    image_block = f"![{cover_caption or 'Cover image'}]({cover_url})"
    if cover_caption:
        image_block += f"\n*{cover_caption}*"
    lines = content.splitlines()
    for index, line in enumerate(lines):
        if re.match(r"^#\s+", line):
            return "\n".join(lines[: index + 1] + ["", image_block, ""] + lines[index + 1:])
    return image_block + "\n\n" + content


def to_html(content: str, title: str, cover_src: Optional[str] = None, cover_caption: str = "",
            attributions: Optional[List[str]] = None) -> str:
    """Standalone HTML page for the export bundle.

    Raw HTML in the draft is escaped (the draft is model output built from
    untrusted web pages), and only http(s) or relative links are kept.
    """
    safe_markdown = content.replace("<", "&lt;")
    body_html = md_lib.markdown(safe_markdown, extensions=["extra", "sane_lists"])
    body_html = re.sub(r'href="(?!https?://|#|images/)[^"]*"', 'href="#"', body_html)
    cover = ""
    if cover_src:
        cover = f'<figure><img src="{html.escape(cover_src)}" alt="{html.escape(cover_caption or title)}">'
        if cover_caption:
            cover += f"<figcaption>{html.escape(cover_caption)}</figcaption>"
        cover += "</figure>"
    credits = ""
    if attributions:
        credits = "<footer><h2>Image credits</h2><ul>" + "".join(
            f"<li>{html.escape(a)}</li>" for a in attributions) + "</ul></footer>"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>
body{{margin:0;background:#F2EFE8;color:#181817;font:18px/1.65 Georgia,serif}}
main{{max-width:720px;margin:0 auto;padding:40px 16px}}
h1,h2,h3{{font-family:Arial,Helvetica,sans-serif;line-height:1.15;letter-spacing:-.01em}}
a{{color:#6F355C}} img{{max-width:100%;height:auto;display:block}}
figure{{margin:0 0 32px}} figcaption,footer{{font-size:14px;color:#625E58}}
</style></head>
<body><main>{cover}{body_html}{credits}</main></body></html>
"""


def build_export_zip(content: str, title: str, content_format: str, cover_png: Optional[bytes],
                     stock: List[Dict[str, Any]]) -> bytes:
    """Zip with Markdown, HTML, LinkedIn text, the cover image and credits."""
    attributions = [s.get("attribution", "") for s in stock if s.get("attribution")]
    cover_src = "images/cover.png" if cover_png else None
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as bundle:
        bundle.writestr("article.md", to_medium_markdown(content, cover_src, ""))
        bundle.writestr("article.html", to_html(content, title, cover_src, "", attributions))
        bundle.writestr("linkedin.txt", to_linkedin_text(content, content_format))
        if cover_png:
            bundle.writestr("images/cover.png", cover_png)
        credits = ["Stock image candidates (Openverse). Check the licence before use.", ""]
        for item in stock:
            credits.append(f"- {item.get('attribution', '')}\n  Image: {item.get('url', '')}\n  Page: {item.get('landing_url', '')}")
        bundle.writestr("IMAGE_CREDITS.txt", "\n".join(credits) + "\n")
    return buffer.getvalue()
