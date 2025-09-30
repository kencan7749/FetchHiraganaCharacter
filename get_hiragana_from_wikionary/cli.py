from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence

import httpx

from .downloader import download_hiragana_images


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Download Hiragana glyph images from Wiktionary.",
    )
    parser.add_argument(
        "text",
        help="Hiragana string whose glyph images should be downloaded.",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("hiragana_images"),
        help="Directory where images will be saved (default: %(default)s)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=10.0,
        help="HTTP timeout in seconds (default: %(default)s)",
    )

    args = parser.parse_args(argv)

    with httpx.Client(timeout=args.timeout) as client:
        downloads = download_hiragana_images(args.text, args.output, client=client)

    for character, path in downloads.items():
        print(f"{character}\t{path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
