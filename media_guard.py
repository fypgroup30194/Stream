"""Image URL validation with safe local fallbacks."""
import logging
import urllib.request
from functools import lru_cache
from pathlib import Path

logger = logging.getLogger("aetherstream.media")
FALLBACK_POSTER = "assets/fallback_poster.svg"
FALLBACK_BACKDROP = "assets/fallback_backdrop.svg"


@lru_cache(maxsize=1024)
def probe_image_url(url: str, timeout: float = 2.5) -> bool:
    if not url or not url.startswith("https://"):
        return False
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "AetherStream/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            content_type = resp.headers.get("Content-Type", "").lower()
            return resp.status == 200 and content_type.startswith("image/")
    except Exception as exc:
        logger.debug("Image URL check failed for %s: %s", url, exc)
        return False


def resolve_image(url: str | None, kind: str = "poster") -> str:
    fallback = FALLBACK_POSTER if kind == "poster" else FALLBACK_BACKDROP
    if url:
        path = Path(url)
        if path.is_file():
            return str(path)
        if url.startswith("https://") and probe_image_url(url):
            return url
    return fallback


def repair_catalogue_images(offline_safe: bool = True) -> dict:
    from database import get_conn
    checked = repaired = 0
    with get_conn() as conn:
        rows = conn.execute("SELECT id,poster_url,backdrop_url FROM titles").fetchall()
        for row in rows:
            checked += 1
            poster = resolve_image(row["poster_url"], "poster")
            backdrop = resolve_image(row["backdrop_url"], "backdrop")
            if poster != row["poster_url"] or backdrop != row["backdrop_url"]:
                repaired += 1
                conn.execute("UPDATE titles SET poster_url=?,poster_valid=?,backdrop_url=?,backdrop_valid=? WHERE id=?", (poster, int(poster != FALLBACK_POSTER), backdrop, int(backdrop != FALLBACK_BACKDROP), row["id"]))
        conn.commit()
    return {"checked": checked, "repaired_or_fallback": repaired}
