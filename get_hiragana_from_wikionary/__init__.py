"""Utilities for downloading Hiragana glyph images from Wiktionary."""

from .downloader import HiraganaImageNotFoundError, download_hiragana_images

__all__ = ["download_hiragana_images", "HiraganaImageNotFoundError"]
