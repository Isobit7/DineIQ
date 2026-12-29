"""Deterministic local WebP cuisine photography loader (zero external runtime URLs)."""

from __future__ import annotations

import base64
import hashlib
from functools import lru_cache
from pathlib import Path

from config.paths import CUISINE_IMAGES_DIR as ASSETS_DIR

CUISINE_TO_FOLDER: dict[str, str] = {
    "burgers": "burgers",
    "pizza": "pizza",
    "chinese": "chinese",
    "indian": "indian",
    "japanese": "japanese",
    "thai": "thai",
    "chicken dishes": "chicken_dishes",
    "kebabs/mediterranean": "kebabs_mediterranean",
}


def _cuisine_key(cuisine: str | None) -> str:
    if not cuisine:
        return ""
    norm = str(cuisine).strip().lower()
    return CUISINE_TO_FOLDER.get(norm, norm.replace("/", "_").replace(" ", "_"))


@lru_cache(maxsize=64)
def _read_data_uri(path_str: str) -> str:
    p = Path(path_str)
    if not p.is_file():
        return ""
    mime = "image/webp" if p.suffix.lower() == ".webp" else "image/png"
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


@lru_cache(maxsize=32)
def _list_cuisine_files(folder_name: str) -> tuple[Path, ...]:
    folder = ASSETS_DIR / folder_name
    if not folder.is_dir():
        return ()
    files = sorted(
        [p for p in folder.iterdir() if p.suffix.lower() in {".webp", ".png", ".jpg", ".jpeg"}],
        key=lambda p: p.name,
    )
    return tuple(files)


def get_image_path(restaurant_id: str | int, cuisine: str | None) -> Path | None:
    """Deterministically map (RestaurantID, CuisineType) to one local optimized photo."""
    folder = _cuisine_key(cuisine)
    files = _list_cuisine_files(folder) if folder else ()
    if not files:
        fb = ASSETS_DIR / "fallback.webp"
        return fb if fb.is_file() else None
    digest = hashlib.sha256(f"{restaurant_id}|{folder}".encode("utf-8")).digest()
    idx = int.from_bytes(digest[:4], "big") % len(files)
    return files[idx]


def get_image_data_uri(restaurant_id: str | int, cuisine: str | None) -> str:
    """Return base64 data URI for inline circular food thumbnails (cached in memory)."""
    p = get_image_path(restaurant_id, cuisine)
    if p is None:
        return ""
    return _read_data_uri(str(p))


def get_cuisine_sample_uris(cuisine: str | None, limit: int = 3) -> list[str]:
    """Return up to `limit` sample food photo URIs for a cuisine."""
    files = _list_cuisine_files(_cuisine_key(cuisine))[:limit]
    return [_read_data_uri(str(p)) for p in files if p.is_file()]
