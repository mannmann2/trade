"""HTTP client for the Dash FastAPI backend."""
import os
from typing import Generator

import httpx

API_BASE = os.getenv("DASH_API_URL", "http://localhost:8000")


# ── helpers ────────────────────────────────────────────────────────────────

def _get(path: str, **params) -> list | dict:
    r = httpx.get(f"{API_BASE}{path}", params={k: v for k, v in params.items() if v is not None}, timeout=30)
    r.raise_for_status()
    return r.json()


def _post(path: str, json: dict | None = None, **params) -> dict | list:
    r = httpx.post(f"{API_BASE}{path}", json=json, params=params, timeout=60)
    r.raise_for_status()
    return r.json()


def _put(path: str, json: dict) -> dict:
    r = httpx.put(f"{API_BASE}{path}", json=json, timeout=30)
    r.raise_for_status()
    return r.json()


def _delete(path: str, **params) -> dict:
    r = httpx.delete(f"{API_BASE}{path}", params=params, timeout=30)
    r.raise_for_status()
    return r.json()


# ── auth ───────────────────────────────────────────────────────────────────

def get_auth_status() -> dict:
    return _get("/auth/status")


def check_password(password: str) -> dict | None:
    """Return {"token": "..."} if correct, else None."""
    try:
        return _post("/api/auth/login", json={"password": password})
    except httpx.HTTPStatusError:
        return None


def verify_token(token: str) -> bool:
    """Return True if the token is still valid."""
    try:
        _post("/api/auth/verify", json={"token": token})
        return True
    except httpx.HTTPStatusError:
        return False


def disconnect(provider: str) -> dict:
    return _delete(f"/auth/disconnect/{provider}")


def spotify_auth_url() -> str:
    return f"{API_BASE}/auth/spotify"


def strava_auth_url() -> str:
    return f"{API_BASE}/auth/strava"


# ── spotify ────────────────────────────────────────────────────────────────

def spotify_debug(path: str, params: dict | None = None, method: str = "GET", body: dict | None = None) -> dict:
    return _post("/api/spotify/debug", json={"path": path, "params": params or {}, "method": method, "body": body})


def get_recent_tracks(limit: int = 50) -> list:
    return _get("/api/spotify/recent", limit=limit)


def sync_recent_tracks() -> dict:
    return _post("/api/spotify/sync-recent")


def save_track(track_id: str) -> dict:
    return _post(f"/api/spotify/save-track/{track_id}")


def get_releases() -> list:
    return _get("/api/spotify/releases")


def sync_releases() -> dict:
    return _post("/api/spotify/sync-releases")


def sync_saved_albums() -> dict:
    return _post("/api/spotify/sync-saved")


def get_recommendations() -> list:
    return _post("/api/spotify/recommend")


def get_spotify_stats() -> dict:
    return _get("/api/spotify/stats")


def get_unfinished_albums() -> list[dict]:
    return _get("/api/spotify/unfinished-albums")


# ── strava ─────────────────────────────────────────────────────────────────

def strava_debug(path: str, params: dict | None = None) -> dict:
    return _post("/api/strava/debug", json={"path": path, "params": params or {}})


def get_activities(limit: int = 20) -> list:
    return _get("/api/strava/activities", limit=limit)


def sync_activities() -> dict:
    return _post("/api/strava/sync")


# ── blog ───────────────────────────────────────────────────────────────────

def list_posts(limit: int = 50) -> list:
    return _get("/api/blog", limit=limit)


def get_post(slug: str) -> dict:
    return _get(f"/api/blog/{slug}")


def create_post(title: str, content: str = "", tags: str = "", published: bool = False) -> dict:
    return _post("/api/blog", json={"title": title, "content": content, "tags": tags, "published": published})


def update_post(slug: str, title: str | None = None, content: str | None = None,
                tags: str | None = None, published: bool | None = None) -> dict:
    body = {}
    if title is not None:
        body["title"] = title
    if content is not None:
        body["content"] = content
    if tags is not None:
        body["tags"] = tags
    if published is not None:
        body["published"] = published
    return _put(f"/api/blog/{slug}", json=body)


def delete_post(slug: str) -> dict:
    return _delete(f"/api/blog/{slug}")


# ── feed ───────────────────────────────────────────────────────────────────

def get_feed(offset: int = 0, limit: int = 50) -> list:
    return _get("/api/feed", offset=offset, limit=limit)


def get_feed_track_counts() -> dict:
    """Return {date_str: count} for all days in the full history."""
    return _get("/api/feed/track-counts")


# ── kworb ──────────────────────────────────────────────────────────────────

def get_artist_trends() -> list:
    return _get("/api/kworb/trends")


def scrape_artist_trends(limit: int = 500) -> list:
    return _post("/api/kworb/scrape", limit=limit)


# ── chat ───────────────────────────────────────────────────────────────────

def _parse_sse_event(event_block: str) -> str | None:
    """Parse one SSE event block into a text token. Returns None on [DONE]."""
    lines = []
    for line in event_block.split("\n"):
        if line.startswith("data: "):
            data = line[6:]
            if data == "[DONE]":
                return None
            lines.append(data)
    return "\n".join(lines) if lines else ""


def stream_chat(message: str, session_id: str, page_context: str = "home") -> Generator[str, None, None]:
    """Generator that yields text chunks from the chat SSE stream."""
    with httpx.Client(timeout=None) as client:
        with client.stream(
            "POST",
            f"{API_BASE}/api/chat",
            json={"message": message, "session_id": session_id, "page_context": page_context},
        ) as response:
            response.raise_for_status()
            buffer = ""
            for chunk in response.iter_text():
                buffer += chunk
                while "\n\n" in buffer:
                    event, buffer = buffer.split("\n\n", 1)
                    text = _parse_sse_event(event)
                    if text is None:
                        return
                    if text:
                        yield text


def clear_chat(session_id: str) -> dict:
    return _delete("/api/chat", session_id=session_id)


# ── garmin ─────────────────────────────────────────────────────────────────

def garmin_login() -> dict:
    return _post("/api/garmin/login")


def garmin_login_mfa(code: str) -> dict:
    return _post("/api/garmin/login/mfa", json={"code": code})


def garmin_status() -> dict:
    return _get("/api/garmin/status")


def garmin_stats(date: str | None = None) -> dict:
    return _get("/api/garmin/stats", date=date)


def garmin_user_summary(date: str | None = None) -> dict:
    return _get("/api/garmin/user-summary", date=date)


def garmin_heart_rates(date: str | None = None) -> dict:
    return _get("/api/garmin/heart-rates", date=date)


def garmin_sleep(date: str | None = None) -> dict:
    return _get("/api/garmin/sleep", date=date)


def garmin_steps(date: str | None = None) -> dict:
    return _get("/api/garmin/steps", date=date)


def garmin_body_composition(date: str | None = None) -> dict:
    return _get("/api/garmin/body-composition", date=date)


def garmin_activities(start: int = 0, limit: int = 20) -> list:
    return _get("/api/garmin/activities", start=start, limit=limit)


def garmin_logout() -> dict:
    return _delete("/api/garmin/logout")


def garmin_max_metrics(
    cdate: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    days: int = 90,
) -> list | dict:
    return _get("/api/garmin/max-metrics", cdate=cdate, date_from=date_from, date_to=date_to, days=days)


def garmin_connect_proxy(path: str) -> dict:
    """Call any Garmin Connect endpoint via the backend proxy."""
    return _get(f"/api/garmin/connect/{path.lstrip('/')}")


def garmin_debug(path: str, params: dict | None = None) -> dict:
    return _post("/api/garmin/debug", json={"path": path, "params": params or {}})


def garmin_body_battery(
    date: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> list:
    return _get("/api/garmin/body-battery", date=date, date_from=date_from, date_to=date_to)


def garmin_body_battery_events(date: str | None = None) -> list:
    return _get("/api/garmin/body-battery-events", date=date)


def garmin_call_method(method: str, **kwargs) -> any:
    """Call any get_* garminconnect method by name."""
    return _post("/api/garmin/method", json={"method": method, "kwargs": {k: str(v) for k, v in kwargs.items() if v is not None}})


# ── trading 212 ────────────────────────────────────────────────────────────
# Credentials are held entirely in backend settings; only environment is passed from the UI.

def t212_get(path: str, environment: str, **params) -> dict:
    r = httpx.get(
        f"{API_BASE}/api/t212{path}",
        headers={"x-t212-environment": environment},
        params={k: v for k, v in params.items() if v is not None},
        timeout=30,
    )
    r.raise_for_status()
    return r.json()


def t212_post(path: str, environment: str, body: dict) -> dict:
    r = httpx.post(
        f"{API_BASE}/api/t212{path}",
        headers={"x-t212-environment": environment},
        json=body,
        timeout=30,
    )
    r.raise_for_status()
    return r.json()


def t212_delete(path: str, environment: str) -> dict:
    r = httpx.delete(
        f"{API_BASE}/api/t212{path}",
        headers={"x-t212-environment": environment},
        timeout=30,
    )
    r.raise_for_status()
    return r.json()


# ── formatting helpers ─────────────────────────────────────────────────────

def fmt_duration(ms: int) -> str:
    s = ms // 1000
    return f"{s // 60}:{s % 60:02d}"


def fmt_distance(meters: float) -> str:
    km = meters / 1000
    return f"{km:.2f} km"


def fmt_pace(meters: float, seconds: int) -> str:
    if meters <= 0:
        return "—"
    pace_sec = seconds / (meters / 1000)
    return f"{int(pace_sec // 60)}:{int(pace_sec % 60):02d} /km"


def fmt_time(seconds: int) -> str:
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}h {m}m"
    return f"{m}m {s}s"


# ── Gmail ──────────────────────────────────────────────────────────────────

def gmail_auth_url() -> str:
    return f"{API_BASE}/auth/gmail"


def gmail_get_sources() -> list[dict]:
    """Return the configured newsletter sources."""
    return _get("/api/gmail/sources").get("sources", [])


def gmail_list_emails(limit: int = 50) -> dict:
    """Returns {"emails": [...], "sources": [...]}."""
    return _get("/api/gmail/emails", limit=limit)


def gmail_get_body(message_id: str) -> dict:
    return _get(f"/api/gmail/emails/{message_id}/body")


def gmail_archive(message_id: str) -> dict:
    return _post(f"/api/gmail/emails/{message_id}/archive")


# ── Photos ─────────────────────────────────────────────────────────────────

def photos_list() -> list[dict]:
    return _get("/api/photos").get("images", [])
