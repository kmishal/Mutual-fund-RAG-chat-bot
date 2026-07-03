from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Iterable, Optional

import httpx

from backend.types import FetchResult


class SourceApprovalError(ValueError):
    def __init__(self, source_url: str):
        self.source_url = source_url
        super().__init__(f"Source URL is not in the approved registry: {source_url}")


def create_approved_source_set(funds: Iterable[Dict[str, Any]]) -> set:
    return {fund["sourceUrl"] for fund in funds}


def fetch_approved_source(
    source_url: str,
    *,
    approved_source_urls: set,
    fetch_impl: Optional[Callable[..., Any]] = None,
    retries: int = 1,
    timeout_ms: int = 15000,
    now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
) -> Dict[str, Any]:
    if source_url not in approved_source_urls:
        raise SourceApprovalError(source_url)

    attempts = max(1, retries + 1)
    last_error: Optional[str] = None

    for attempt in range(1, attempts + 1):
        fetched_at = now().isoformat()
        try:
            response = fetch_with_timeout(
                source_url, timeout_ms=timeout_ms, fetch_impl=fetch_impl
            )
            status = get_response_status(response)

            if not response_is_success(response):
                last_error = f"HTTP {status}"
                if attempt < attempts and should_retry_status(status):
                    continue
                return asdict(
                    FetchResult(
                        ok=False,
                        sourceUrl=source_url,
                        status=status,
                        fetchedAt=fetched_at,
                        html=None,
                        error=last_error,
                    )
                )

            return asdict(
                FetchResult(
                    ok=True,
                    sourceUrl=source_url,
                    status=status,
                    fetchedAt=fetched_at,
                    html=get_response_text(response),
                    error=None,
                )
            )
        except Exception as error:
            last_error = str(error)
            if attempt < attempts:
                continue

            return asdict(
                FetchResult(
                    ok=False,
                    sourceUrl=source_url,
                    status=None,
                    fetchedAt=fetched_at,
                    html=None,
                    error=last_error,
                )
            )

    return asdict(
        FetchResult(
            ok=False,
            sourceUrl=source_url,
            status=None,
            fetchedAt=now().isoformat(),
            html=None,
            error=last_error or "Unknown fetch failure",
        )
    )


def fetch_fund_source(fund: Dict[str, Any], **options: Any) -> Dict[str, Any]:
    return fetch_approved_source(fund["sourceUrl"], **options)


def fetch_with_timeout(
    source_url: str,
    *,
    timeout_ms: int,
    fetch_impl: Optional[Callable[..., Any]] = None,
) -> Any:
    headers = {
        "user-agent": "mutual-funds-rag-chatbot/0.2 (+https://groww.in/mutual-funds)"
    }
    timeout_seconds = timeout_ms / 1000
    if fetch_impl is not None:
        return fetch_impl(source_url, timeout=timeout_seconds, headers=headers)

    return httpx.get(
        source_url,
        follow_redirects=True,
        timeout=timeout_seconds,
        headers=headers,
    )


def should_retry_status(status: Optional[int]) -> bool:
    return status in {408, 429} or (status is not None and status >= 500)


def get_response_status(response: Any) -> int:
    return int(getattr(response, "status_code", getattr(response, "status", 0)))


def response_is_success(response: Any) -> bool:
    if hasattr(response, "is_success"):
        return bool(response.is_success)
    status = get_response_status(response)
    return 200 <= status < 300


def get_response_text(response: Any) -> str:
    text = getattr(response, "text", None)
    if callable(text):
        return text()
    return str(text if text is not None else "")

