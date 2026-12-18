import json
import os
from collections import Counter
from functools import lru_cache
from pathlib import Path

from homepedia_api.collection_models import CollectionSource

BRONZE_DIR = Path(
    os.environ.get(
        "HOMEPEDIA_BRONZE_DIR", Path(__file__).resolve().parents[4] / "scripts" / "ingestion"
    )
)
PAGED_SOURCES = {
    "dpe": "Diagnostics de performance énergétique",
    "georisques": "Zonage sismique et TRI (Géorisques)",
    "plu": "Règlements d'urbanisme",
    "zonage": "Zonage d'urbanisme",
}


@lru_cache(maxsize=1)
def collection_sources() -> dict[str, CollectionSource]:
    entries = json.loads((BRONZE_DIR / "sources.json").read_text())
    counts = Counter(row["source"] for row in entries)
    sources: dict[str, CollectionSource] = {}
    for entry in entries:
        code = entry["source"]
        title = entry["title"] if counts[code] == 1 else f"{counts[code]} fichiers"
        sources[code] = CollectionSource(code=code, title=title)
    sources.update(
        {code: CollectionSource(code=code, title=title) for code, title in PAGED_SOURCES.items()}
    )
    return sources
