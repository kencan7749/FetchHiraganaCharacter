from __future__ import annotations

from collections.abc import Iterable
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, Final
from urllib.parse import quote, urljoin, urlparse

import httpx

__all__ = [
    "HiraganaImageNotFoundError",
    "download_hiragana_images",
]


WIKTIONARY_BASE_URL: Final[str] = "https://en.wiktionary.org"
ENTRY_URL_TEMPLATE: Final[str] = f"{WIKTIONARY_BASE_URL}/wiki/{{}}"
_DEFAULT_TIMEOUT = httpx.Timeout(10.0)


class HiraganaImageNotFoundError(RuntimeError):
    """Raised when the Wiktionary entry does not expose a Hiragana glyph image."""


class _HiraganaImageExtractor(HTMLParser):
    """HTML parser that extracts the first Hiragana glyph image URL."""

    def __init__(self) -> None:
        super().__init__()
        self.image_url: str | None = None

    def handle_starttag(
        self, tag: str, attrs: Iterable[tuple[str, str | None]]
    ) -> None:  # noqa: D401
        if tag != "img" or self.image_url is not None:
            return
        attr_map = {name: value for name, value in attrs}
        src = attr_map.get("src")
        if src and "Hiragana_letter" in src:
            self.image_url = src


def download_hiragana_images(
    text: str,
    output_dir: Path,
    *,
    client: httpx.Client | None = None,
) -> Dict[str, Path]:
    """Download Hiragana glyph images for *text* into *output_dir*.

    Args:
        text: Hiragana string whose glyphs should be downloaded.
        output_dir: Directory where images are stored.
        client: Optional httpx client to reuse. Caller retains ownership.

    Returns:
        Mapping from each unique Hiragana character in *text* to the path of the
        downloaded image.

    Raises:
        ValueError: If *text* contains non-Hiragana characters.
        HiraganaImageNotFoundError: If an entry page lacks the expected image.
        httpx.HTTPStatusError: If Wiktionary responds with an HTTP error.
    """

    characters = _collect_unique_hiragana(text)
    if not characters:
        return {}

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    owns_client = client is None
    http_client = client or httpx.Client(timeout=_DEFAULT_TIMEOUT)
    downloads: Dict[str, Path] = {}

    try:
        for character in characters:
            page_url = ENTRY_URL_TEMPLATE.format(quote(character))
            page_response = http_client.get(page_url)
            page_response.raise_for_status()

            image_url = _extract_image_url(page_response.text)
            normalized_image_url = _normalize_image_url(image_url)

            image_response = http_client.get(normalized_image_url)
            image_response.raise_for_status()

            extension = _detect_extension(normalized_image_url)
            filename = f"{character}{extension}"
            destination = output_dir / filename
            destination.write_bytes(image_response.content)
            downloads[character] = destination
    finally:
        if owns_client:
            http_client.close()

    return downloads


def _collect_unique_hiragana(text: str) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for char in text:
        if char.isspace():
            continue
        if not _is_hiragana(char):
            raise ValueError(f"Character '{char}' is not a Hiragana glyph")
        if char not in seen:
            seen.add(char)
            ordered.append(char)
    return ordered


def _is_hiragana(char: str) -> bool:
    if len(char) != 1:
        return False
    codepoint = ord(char)
    return 0x3040 <= codepoint <= 0x309F


def _extract_image_url(html: str) -> str:
    parser = _HiraganaImageExtractor()
    parser.feed(html)
    if parser.image_url is None:
        raise HiraganaImageNotFoundError("Hiragana image src attribute not found")
    return parser.image_url


def _normalize_image_url(src: str) -> str:
    if src.startswith("//"):
        return "https:" + src
    if src.startswith("http://"):
        return "https://" + src[len("http://") :]
    if src.startswith("https://"):
        return src
    return urljoin(WIKTIONARY_BASE_URL, src)


def _detect_extension(url: str) -> str:
    suffix = Path(urlparse(url).path).suffix
    return suffix or ".png"
