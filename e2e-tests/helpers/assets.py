"""Test asset generators (valid binary images and invalid/malicious upload payloads)."""

from __future__ import annotations

from pathlib import Path
from typing import Tuple

from PIL import Image, ImageDraw


def create_png(
    directory: Path,
    filename: str = "e2e_slide.png",
    size: Tuple[int, int] = (1280, 720),
    color: Tuple[int, int, int] = (0, 74, 173),
    accent: Tuple[int, int, int] = (93, 224, 230),
) -> Path:
    """Create a real non-empty PNG banner image on disk."""
    directory.mkdir(parents=True, exist_ok=True)
    out = directory / filename
    img = Image.new("RGB", size, color=color)
    draw = ImageDraw.Draw(img)
    w, h = size
    draw.rectangle([w // 10, h // 5, (w * 9) // 10, (h * 4) // 5], outline=accent, width=6)
    draw.ellipse([w // 4, h // 3, (w * 3) // 4, (h * 2) // 3], fill=accent)
    img.save(out, format="PNG")
    return out


def create_jpg(
    directory: Path,
    filename: str = "e2e_banner.jpg",
    size: Tuple[int, int] = (1280, 720),
    color: Tuple[int, int, int] = (3, 27, 84),
) -> Path:
    """Create a real non-empty JPEG image on disk."""
    directory.mkdir(parents=True, exist_ok=True)
    out = directory / filename
    img = Image.new("RGB", size, color=color)
    draw = ImageDraw.Draw(img)
    w, h = size
    draw.rectangle([40, 40, w - 40, h - 40], outline=(203, 108, 230), width=8)
    img.save(out, format="JPEG", quality=90)
    return out


def create_webp(
    directory: Path,
    filename: str = "e2e_block.webp",
    size: Tuple[int, int] = (640, 360),
) -> Path:
    """Create a real non-empty WEBP image on disk."""
    directory.mkdir(parents=True, exist_ok=True)
    out = directory / filename
    img = Image.new("RGB", size, color=(48, 207, 50))
    img.save(out, format="WEBP")
    return out


def create_gif(
    directory: Path,
    filename: str = "e2e_anim.gif",
    size: Tuple[int, int] = (320, 180),
) -> Path:
    """Create a real non-empty GIF image on disk."""
    directory.mkdir(parents=True, exist_ok=True)
    out = directory / filename
    img = Image.new("RGB", size, color=(56, 182, 255))
    img.save(out, format="GIF")
    return out


def create_fake_exe_as_png(directory: Path, filename: str = "malicious.png") -> Path:
    """Create a PE/MZ executable header disguised with a .png extension."""
    directory.mkdir(parents=True, exist_ok=True)
    out = directory / filename
    out.write_bytes(b"MZ\x90\x00\x03\x00\x00\x00This program cannot be run in DOS mode.")
    return out


def create_xss_svg(directory: Path, filename: str = "xss_probe.svg") -> Path:
    """Create an SVG payload containing an inline <script> tag."""
    directory.mkdir(parents=True, exist_ok=True)
    out = directory / filename
    out.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg"><script>window.__xss=1;alert(1)</script></svg>',
        encoding="utf-8",
    )
    return out


def create_zero_byte_png(directory: Path, filename: str = "empty.png") -> Path:
    """Create a zero-byte .png file."""
    directory.mkdir(parents=True, exist_ok=True)
    out = directory / filename
    out.write_bytes(b"")
    return out


def create_text_file(directory: Path, filename: str = "not_an_image.txt") -> Path:
    """Create a plain text file for invalid-extension upload testing."""
    directory.mkdir(parents=True, exist_ok=True)
    out = directory / filename
    out.write_text("plain text payload", encoding="utf-8")
    return out
