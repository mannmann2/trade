"""Tiny SQLite-backed TTL cache for expensive external calls (yfinance, news).

Single-process server, so a DB-backed cache survives restarts and keeps the
picker's per-ticker sector lookups — the hottest path — from re-hitting
yfinance on every scoring run. Empty/failed results are never cached so a
transient upstream error doesn't get pinned for the full TTL.
"""
from __future__ import annotations

import functools
import json
import time
from typing import Any, Callable

import db

# Common TTLs (seconds).
MINUTE = 60
HOUR = 3600
DAY = 86400


def get(namespace: str, key: str) -> Any | None:
    row = db.query_one(
        "SELECT payload, expires_at FROM yf_cache WHERE namespace = ? AND key = ?",
        namespace, key,
    )
    if not row:
        return None
    if row["expires_at"] is not None and row["expires_at"] < time.time():
        return None
    return json.loads(row["payload"])


def put(namespace: str, key: str, value: Any, ttl: float) -> None:
    db.execute(
        "INSERT OR REPLACE INTO yf_cache (namespace, key, payload, expires_at) "
        "VALUES (?, ?, ?, ?)",
        namespace, key, json.dumps(value, default=str), time.time() + ttl,
    )


def cached(ttl: float, namespace: str | None = None) -> Callable:
    """Decorator: cache a function's JSON-serialisable return value by its args.

    Falsy/empty returns ([], {}, None, 0, "") are treated as misses and not
    stored, so failures stay retryable.
    """
    def deco(fn: Callable) -> Callable:
        ns = namespace or fn.__name__

        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            key = json.dumps([args, kwargs], default=str, sort_keys=True)
            hit = get(ns, key)
            if hit is not None:
                return hit
            result = fn(*args, **kwargs)
            if result:
                put(ns, key, result, ttl)
            return result

        return wrapper
    return deco
