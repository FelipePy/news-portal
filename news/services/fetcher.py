from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
import threading
import time
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx
from django.utils import timezone

from news.models import DomainAccessState, SearchJob

DEFAULT_CRAWL_DELAY_SECONDS = 5.0
ROBOTS_CACHE_TTL = timedelta(hours=24)
RATE_LIMIT_BACKOFF = timedelta(minutes=2)
FORBIDDEN_BACKOFF = timedelta(minutes=10)
SERVER_ERROR_BACKOFF = timedelta(minutes=1)
USER_AGENT = "webscraping-elnino/0.1"

LogCallback = Callable[[SearchJob, str, str], None]


class ResponsibleFetcher:
    def __init__(self, sleep_func: Callable[[float], None] = time.sleep) -> None:
        self._sleep = sleep_func
        self._locks: dict[str, threading.Lock] = {}
        self._locks_guard = threading.Lock()

    def get(
        self,
        client: httpx.Client,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        job: SearchJob | None = None,
        log: LogCallback | None = None,
    ) -> httpx.Response | None:
        domain = _domain_from_url(url)
        if not domain:
            return None

        with self._lock_for(domain):
            state, _ = DomainAccessState.objects.get_or_create(
                domain=domain,
                defaults={"robots_txt_url": _robots_url(url)},
            )
            if not state.robots_txt_url:
                state.robots_txt_url = _robots_url(url)
                state.save(update_fields=["robots_txt_url"])

            self._refresh_robots_if_needed(client, state, headers)

            now = timezone.now()
            if state.blocked_until and state.blocked_until > now:
                _log(job, log, "warning", f"Dominio {domain} em backoff ate {state.blocked_until:%Y-%m-%d %H:%M:%S}.")
                return None

            if not self._is_allowed(state, url):
                _log(job, log, "warning", f"robots.txt bloqueou a URL: {url}")
                return None

            self._wait_for_domain_turn(state)
            try:
                response = client.get(url, headers=headers)
            except httpx.HTTPError:
                self._record_transport_error(state)
                raise
            self._record_response(state, response.status_code)
            response.raise_for_status()
            return response

    def _lock_for(self, domain: str) -> threading.Lock:
        with self._locks_guard:
            lock = self._locks.get(domain)
            if lock is None:
                lock = threading.Lock()
                self._locks[domain] = lock
            return lock

    def _refresh_robots_if_needed(
        self,
        client: httpx.Client,
        state: DomainAccessState,
        headers: dict[str, str] | None,
    ) -> None:
        if state.robots_fetched_at and timezone.now() - state.robots_fetched_at < ROBOTS_CACHE_TTL:
            return

        content = ""
        status_code = None
        try:
            response = client.get(state.robots_txt_url, headers=headers)
            status_code = response.status_code
            if response.status_code < 400:
                content = response.text
        except httpx.HTTPError:
            content = state.robots_txt_content

        parser = _robots_parser(state.robots_txt_url, content)
        state.robots_txt_content = content
        state.robots_fetched_at = timezone.now()
        state.crawl_delay = parser.crawl_delay(USER_AGENT)
        if status_code is not None:
            state.last_requested_at = timezone.now()
            state.last_status_code = status_code
        state.save(
            update_fields=[
                "robots_txt_content",
                "robots_fetched_at",
                "crawl_delay",
                "last_requested_at",
                "last_status_code",
            ]
        )

    def _is_allowed(self, state: DomainAccessState, url: str) -> bool:
        parser = _robots_parser(state.robots_txt_url, state.robots_txt_content)
        return parser.can_fetch(USER_AGENT, url)

    def _wait_for_domain_turn(self, state: DomainAccessState) -> None:
        if not state.last_requested_at:
            return

        delay = state.crawl_delay if state.crawl_delay is not None else DEFAULT_CRAWL_DELAY_SECONDS
        next_allowed_at = state.last_requested_at + timedelta(seconds=delay)
        wait_seconds = (next_allowed_at - timezone.now()).total_seconds()
        if wait_seconds > 0:
            self._sleep(wait_seconds)

    def _record_response(self, state: DomainAccessState, status_code: int) -> None:
        now = timezone.now()
        state.last_requested_at = now
        state.last_status_code = status_code
        state.blocked_until = _blocked_until(status_code, now)
        state.save(update_fields=["last_requested_at", "last_status_code", "blocked_until"])

    def _record_transport_error(self, state: DomainAccessState) -> None:
        now = timezone.now()
        state.last_requested_at = now
        state.blocked_until = now + SERVER_ERROR_BACKOFF
        state.save(update_fields=["last_requested_at", "blocked_until"])


def _robots_parser(robots_url: str, content: str) -> RobotFileParser:
    parser = RobotFileParser(robots_url)
    parser.parse(content.splitlines())
    return parser


def _blocked_until(status_code: int, now):
    if status_code == 429:
        return now + RATE_LIMIT_BACKOFF
    if status_code == 403:
        return now + FORBIDDEN_BACKOFF
    if status_code >= 500:
        return now + SERVER_ERROR_BACKOFF
    return None


def _domain_from_url(url: str) -> str:
    parsed = urlparse(url)
    return parsed.netloc.lower()


def _robots_url(url: str) -> str:
    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}/robots.txt"


def _log(job: SearchJob | None, log: LogCallback | None, level: str, message: str) -> None:
    if job and log:
        log(job, level, message)
