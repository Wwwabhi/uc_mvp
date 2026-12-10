"""Three-layer rate limiting (session, salted-IP window, global daily cap) with zero prompt storage."""

from __future__ import annotations

import hashlib
import threading
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

import requests

from src.llm_client import get_secret

SESSION_COOLDOWN_SECONDS = 3.0
SESSION_MAX_REQUESTS = 15
IP_HOURLY_LIMIT = 15
IP_DAILY_LIMIT = 30
GLOBAL_BURST_PER_MINUTE = 30
DEFAULT_DAILY_CAP = 500


@dataclass(frozen=True)
class RateLimitDecision:
    allowed: bool
    reason: Optional[str] = None
    retry_after_seconds: Optional[int] = None


class GlobalRateStore:
    """Thread-safe in-memory rate store shared across a Streamlit instance."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._day_key: str = _utc_day_key()
        self._daily_count: int = 0
        self._minute_window: deque[float] = deque()
        self._ip_windows: dict[str, deque[float]] = {}

    def _rollover_if_needed(self, now: float) -> None:
        current_day = _utc_day_key()
        if current_day != self._day_key:
            self._day_key = current_day
            self._daily_count = 0
            self._ip_windows.clear()

        one_minute_ago = now - 60.0
        while self._minute_window and self._minute_window[0] < one_minute_ago:
            self._minute_window.popleft()

    def check_and_increment(self, ip_hash: str, daily_cap: int) -> RateLimitDecision:
        now = time.time()
        with self._lock:
            self._rollover_if_needed(now)

            if self._daily_count >= daily_cap:
                return RateLimitDecision(
                    allowed=False,
                    reason="Daily capacity has been reached for this prototype. Please try again tomorrow.",
                    retry_after_seconds=3600,
                )

            if len(self._minute_window) >= GLOBAL_BURST_PER_MINUTE:
                return RateLimitDecision(
                    allowed=False,
                    reason="We are handling a lot of requests right now. Please wait a minute and try again.",
                    retry_after_seconds=60,
                )

            ip_hist = self._ip_windows.setdefault(ip_hash, deque())
            day_ago = now - 86400.0
            while ip_hist and ip_hist[0] < day_ago:
                ip_hist.popleft()

            hour_ago = now - 3600.0
            hourly_hits = sum(1 for ts in ip_hist if ts >= hour_ago)
            if hourly_hits >= IP_HOURLY_LIMIT:
                return RateLimitDecision(
                    allowed=False,
                    reason="You have reached the hourly request limit. Please wait a bit before trying again.",
                    retry_after_seconds=300,
                )

            if len(ip_hist) >= IP_DAILY_LIMIT:
                return RateLimitDecision(
                    allowed=False,
                    reason="You have reached today's request limit for this prototype. Please try again tomorrow.",
                    retry_after_seconds=3600,
                )

            self._daily_count += 1
            self._minute_window.append(now)
            ip_hist.append(now)
            return RateLimitDecision(allowed=True)


def _utc_day_key() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


_FALLBACK_STORE = GlobalRateStore()


def get_global_rate_store() -> GlobalRateStore:
    """Return a singleton GlobalRateStore cached across Streamlit reruns."""
    try:
        import streamlit as st

        @st.cache_resource
        def _init_store() -> GlobalRateStore:
            return GlobalRateStore()

        return _init_store()
    except Exception:
        return _FALLBACK_STORE


def hash_client_ip(raw_ip: str, salt: str) -> str:
    """One-way salted SHA-256 hash so raw client IPs are never stored."""
    payload = f"{raw_ip.strip() or 'unknown'}:{salt}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def extract_client_ip_hash() -> str:
    """Extract forwarded IP from Streamlit context headers and return its salted hash."""
    raw_ip = "unknown"
    try:
        import streamlit as st

        headers = getattr(st.context, "headers", None) or {}
        forwarded = headers.get("X-Forwarded-For") or headers.get("x-forwarded-for") or ""
        if forwarded:
            raw_ip = forwarded.split(",")[0].strip()
    except Exception:
        pass
    salt = get_secret("RATE_LIMIT_SALT", "need-card-mvp-default-salt")
    return hash_client_ip(raw_ip, salt)


def _check_upstash_redis(ip_hash: str, daily_cap: int) -> Optional[RateLimitDecision]:
    """Optional distributed rate limit via Upstash Redis REST API (fail-open on error)."""
    redis_url = get_secret("UPSTASH_REDIS_REST_URL").rstrip("/")
    redis_token = get_secret("UPSTASH_REDIS_REST_TOKEN")
    if not redis_url or not redis_token:
        return None

    now_utc = datetime.now(timezone.utc)
    day_key = now_utc.strftime("%Y-%m-%d")
    hour_key = now_utc.strftime("%Y-%m-%d-%H")
    minute_key = now_utc.strftime("%Y-%m-%d-%H-%M")
    global_key = f"nc:global:{day_key}"
    burst_key = f"nc:burst:{minute_key}"
    ip_hour_key = f"nc:ip:{hour_key}:{ip_hash[:24]}"
    ip_day_key = f"nc:ip_day:{day_key}:{ip_hash[:24]}"

    pipeline = [
        ["INCR", global_key],
        ["EXPIRE", global_key, 90000],
        ["INCR", burst_key],
        ["EXPIRE", burst_key, 120],
        ["INCR", ip_hour_key],
        ["EXPIRE", ip_hour_key, 4000],
        ["INCR", ip_day_key],
        ["EXPIRE", ip_day_key, 90000],
    ]
    try:
        resp = requests.post(
            f"{redis_url}/pipeline",
            headers={"Authorization": f"Bearer {redis_token}"},
            json=pipeline,
            timeout=1.5,
        )
        if resp.status_code != 200:
            return None
        results = resp.json()
        global_count = int(results[0]["result"])
        burst_count = int(results[2]["result"])
        ip_hour_count = int(results[4]["result"])
        ip_day_count = int(results[6]["result"])
        if global_count > daily_cap:
            return RateLimitDecision(
                allowed=False,
                reason="Daily capacity has been reached for this prototype. Please try again tomorrow.",
                retry_after_seconds=3600,
            )
        if burst_count > GLOBAL_BURST_PER_MINUTE:
            return RateLimitDecision(
                allowed=False,
                reason="We are handling a lot of requests right now. Please wait a minute and try again.",
                retry_after_seconds=60,
            )
        if ip_hour_count > IP_HOURLY_LIMIT:
            return RateLimitDecision(
                allowed=False,
                reason="You have reached the hourly request limit. Please wait a bit before trying again.",
                retry_after_seconds=300,
            )
        if ip_day_count > IP_DAILY_LIMIT:
            return RateLimitDecision(
                allowed=False,
                reason="You have reached today's request limit for this prototype. Please try again tomorrow.",
                retry_after_seconds=3600,
            )
        return RateLimitDecision(allowed=True)
    except Exception:
        return None


def check_rate_limit(session_state: dict, *, ignore_cooldown: bool = False) -> RateLimitDecision:
    """Enforce session throttling, optional Upstash Redis cap, and global process limits."""
    now = time.time()
    last_ts = float(session_state.get("last_request_ts", 0.0))
    req_count = int(session_state.get("request_count", 0))

    if not ignore_cooldown and last_ts and (now - last_ts) < SESSION_COOLDOWN_SECONDS:
        return RateLimitDecision(
            allowed=False,
            reason="Please wait a couple of seconds before submitting another request.",
            retry_after_seconds=3,
        )

    if req_count >= SESSION_MAX_REQUESTS:
        return RateLimitDecision(
            allowed=False,
            reason="You have reached the request limit for this session. Refresh the page later to continue.",
            retry_after_seconds=600,
        )

    try:
        daily_cap = int(get_secret("DAILY_REQUEST_CAP", str(DEFAULT_DAILY_CAP)))
    except ValueError:
        daily_cap = DEFAULT_DAILY_CAP

    ip_hash = extract_client_ip_hash()
    redis_decision = _check_upstash_redis(ip_hash, daily_cap)
    if redis_decision is not None:
        if not redis_decision.allowed:
            return redis_decision
        session_state["last_request_ts"] = now
        session_state["request_count"] = req_count + 1
        return redis_decision

    store = get_global_rate_store()
    decision = store.check_and_increment(ip_hash, daily_cap=daily_cap)
    if decision.allowed:
        session_state["last_request_ts"] = now
        session_state["request_count"] = req_count + 1
    return decision
