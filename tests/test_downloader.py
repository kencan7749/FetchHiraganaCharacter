from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Dict, Tuple

import httpx
import pytest

from get_hiragana_from_wikionary.downloader import (
    HiraganaImageNotFoundError,
    download_hiragana_images,
)


SAMPLE_HIRAGANA_HTML = """
<html>
  <body>
    <div>
      <table class="wikitable floatright character-info" style="width:25em;">
        <tbody>
          <tr>
            <td colspan="2" style="text-align: center;">
              <span class="skin-invert-image" typeof="mw:File">
                <a href="/wiki/File:Hiragana_letter_A.svg" class="mw-file-description">
                  <img
                    src="//upload.wikimedia.org/wikipedia/commons/thumb/2/2f/Hiragana_letter_A.svg/120px-Hiragana_letter_A.svg.png"
                    decoding="async"
                    width="120"
                    height="120"
                    class="mw-file-element"
                    srcset="//upload.wikimedia.org/wikipedia/commons/thumb/2/2f/Hiragana_letter_A.svg/250px-Hiragana_letter_A.svg.png 1.5x"
                    data-file-width="420"
                    data-file-height="420"
                  />
                </a>
              </span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </body>
</html>
"""

MISSING_IMAGE_HTML = """
<html>
  <body>
    <div>No hiragana image here!</div>
  </body>
</html>
"""


class TrackingTransport(httpx.MockTransport):
    def __init__(self, responses: Dict[Tuple[str, str], httpx.Response]) -> None:
        self.calls: Counter[Tuple[str, str]] = Counter()

        def handler(request: httpx.Request) -> httpx.Response:
            key = (request.method, str(request.url))
            self.calls[key] += 1
            try:
                return responses[key]
            except KeyError as exc:  # pragma: no cover - indicates broken test setup
                available = ", ".join(
                    sorted(f"{method} {url}" for method, url in responses)
                )
                raise AssertionError(
                    f"Unexpected request {key}; have {available}"
                ) from exc

        super().__init__(handler)


def build_client(
    responses: Dict[Tuple[str, str], httpx.Response],
) -> Tuple[httpx.Client, TrackingTransport]:
    transport = TrackingTransport(responses)
    return httpx.Client(transport=transport), transport


def test_download_single_character_saves_png(tmp_path: Path) -> None:
    image_bytes = b"fake image data"
    page_url = "https://en.wiktionary.org/wiki/%E3%81%82"
    image_url = "https://upload.wikimedia.org/wikipedia/commons/thumb/2/2f/Hiragana_letter_A.svg/120px-Hiragana_letter_A.svg.png"

    client, transport = build_client(
        {
            ("GET", page_url): httpx.Response(200, text=SAMPLE_HIRAGANA_HTML),
            ("GET", image_url): httpx.Response(200, content=image_bytes),
        }
    )

    try:
        result = download_hiragana_images("あ", tmp_path, client=client)
    finally:
        client.close()

    assert result == {"あ": tmp_path / "あ.png"}
    output_path = tmp_path / "あ.png"
    assert output_path.is_file()
    assert output_path.read_bytes() == image_bytes

    assert transport.calls[("GET", page_url)] == 1
    assert transport.calls[("GET", image_url)] == 1


def test_download_reuses_fetch_for_duplicate_characters(tmp_path: Path) -> None:
    page_url = "https://en.wiktionary.org/wiki/%E3%81%82"
    image_url = "https://upload.wikimedia.org/wikipedia/commons/thumb/2/2f/Hiragana_letter_A.svg/120px-Hiragana_letter_A.svg.png"

    client, transport = build_client(
        {
            ("GET", page_url): httpx.Response(200, text=SAMPLE_HIRAGANA_HTML),
            ("GET", image_url): httpx.Response(200, content=b"image"),
        }
    )

    try:
        result = download_hiragana_images("あああ", tmp_path, client=client)
    finally:
        client.close()

    assert result == {"あ": tmp_path / "あ.png"}
    assert transport.calls[("GET", page_url)] == 1
    assert transport.calls[("GET", image_url)] == 1


def test_download_raises_when_image_missing(tmp_path: Path) -> None:
    page_url = "https://en.wiktionary.org/wiki/%E3%81%82"

    client, transport = build_client(
        {
            ("GET", page_url): httpx.Response(200, text=MISSING_IMAGE_HTML),
        }
    )

    with client:
        with pytest.raises(HiraganaImageNotFoundError):
            download_hiragana_images("あ", tmp_path, client=client)

    assert (tmp_path / "あ.png").exists() is False


def test_download_rejects_non_hiragana_characters(tmp_path: Path) -> None:
    client, transport = build_client({})

    with client:
        with pytest.raises(ValueError):
            download_hiragana_images("abc", tmp_path, client=client)

    assert transport.calls == Counter()
