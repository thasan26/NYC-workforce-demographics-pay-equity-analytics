"""Download the Local Law 18 Agency Report Table from the NYC Open Data (Socrata) API."""
from __future__ import annotations

import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

from . import config

log = logging.getLogger(__name__)


def _get_page(session: requests.Session, offset: int, retries: int = 4) -> list[dict]:
    params = {"$limit": config.PAGE_SIZE, "$offset": offset, "$order": ":id"}
    headers = {}
    token = os.getenv("NYC_OPEN_DATA_APP_TOKEN")
    if token:  # optional: raises the API rate limit
        headers["X-App-Token"] = token
    for attempt in range(1, retries + 1):
        try:
            resp = session.get(config.SOCRATA_URL, params=params, headers=headers, timeout=60)
            resp.raise_for_status()
            return resp.json()
        except (requests.RequestException, ValueError) as exc:
            if attempt == retries:
                raise RuntimeError(f"NYC Open Data request failed at offset {offset}: {exc}") from exc
            wait = 2 ** attempt
            log.warning("Request failed (%s); retrying in %ss", exc, wait)
            time.sleep(wait)
    return []


def download(dest: Path = config.RAW_FILE) -> pd.DataFrame:
    """Page through the full dataset and cache it as CSV with a metadata sidecar."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    with requests.Session() as session:
        offset = 0
        while True:
            page = _get_page(session, offset)
            rows.extend(page)
            log.info("Fetched %s rows (total %s)", len(page), len(rows))
            if len(page) < config.PAGE_SIZE:
                break
            offset += config.PAGE_SIZE
    if not rows:
        raise RuntimeError("The API returned no rows.")
    df = pd.DataFrame(rows)
    df.to_csv(dest, index=False)
    meta = {
        "source": f"https://data.cityofnewyork.us/d/{config.DATASET_ID}",
        "api": config.SOCRATA_URL,
        "rows": len(df),
        "downloaded_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    dest.with_suffix(".meta.json").write_text(json.dumps(meta, indent=2))
    log.info("Saved %s rows to %s", len(df), dest)
    return df


def load(path: Path = config.RAW_FILE, refresh: bool = False) -> pd.DataFrame:
    """Load the cached CSV (API field names or portal display names), downloading if needed."""
    if refresh or not path.exists():
        return download(path)
    log.info("Loading cached data from %s", path)
    return pd.read_csv(path, dtype=str)
