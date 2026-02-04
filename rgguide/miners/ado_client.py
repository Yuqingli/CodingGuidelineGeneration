"""Azure DevOps REST API client for PR and thread fetching."""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx


@dataclass
class AdoConfig:
    """ADO connection configuration."""
    org: str  # e.g. "msdata.visualstudio.com"
    project: str  # e.g. "Database Systems"
    repo: str  # e.g. "RgManager"
    pat: str  # Personal Access Token
    cache_dir: Path = field(default_factory=lambda: Path(".rgguide-cache"))
    cache_ttl_hours: int = 24


@dataclass
class PullRequest:
    """Represents an ADO pull request."""
    pr_id: int
    title: str
    description: str
    status: str
    created_by: str
    creation_date: datetime
    closed_date: datetime | None
    source_branch: str
    target_branch: str
    reviewers: list[str] = field(default_factory=list)


@dataclass
class ReviewThread:
    """A PR review comment thread."""
    thread_id: int
    pr_id: int
    status: str  # "active", "fixed", "closed", "byDesign", etc.
    comments: list[ReviewComment] = field(default_factory=list)
    file_path: str = ""
    line_number: int = 0


@dataclass
class ReviewComment:
    """A single review comment within a thread."""
    comment_id: int
    thread_id: int
    pr_id: int
    author: str
    content: str
    comment_type: str  # "text", "system", "codeChange"
    published_date: datetime | None = None
    file_path: str = ""
    line_number: int = 0


class AdoClient:
    """Azure DevOps REST API client with caching and rate limit handling."""

    API_VERSION = "7.1"
    MAX_RETRIES = 3
    BASE_BACKOFF = 2.0  # seconds

    def __init__(self, config: AdoConfig, verbose: bool = False) -> None:
        self.config = config
        self.verbose = verbose
        self._client: httpx.Client | None = None
        self._ensure_cache_dir()

    def _ensure_cache_dir(self) -> None:
        self.config.cache_dir.mkdir(parents=True, exist_ok=True)

    @property
    def _base_url(self) -> str:
        org = self.config.org
        # Handle both "dev.azure.com/org" and "org.visualstudio.com" formats
        if ".visualstudio.com" in org:
            return f"https://{org}"
        return f"https://dev.azure.com/{org}"

    @property
    def _repo_url(self) -> str:
        return (
            f"{self._base_url}/{self.config.project}/_apis/git"
            f"/repositories/{self.config.repo}"
        )

    @property
    def client(self) -> httpx.Client:
        if self._client is None or self._client.is_closed:
            self._client = httpx.Client(
                auth=("", self.config.pat),
                timeout=30.0,
                headers={"Accept": "application/json"},
            )
        return self._client

    def close(self) -> None:
        if self._client and not self._client.is_closed:
            self._client.close()

    def __enter__(self) -> AdoClient:
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    # ── Cache ──────────────────────────────────────────────────────────

    def _cache_key(self, endpoint: str, params: dict[str, Any]) -> str:
        raw = f"{endpoint}:{json.dumps(params, sort_keys=True)}"
        return hashlib.sha256(raw.encode()).hexdigest()[:16]

    def _cache_path(self, key: str) -> Path:
        return self.config.cache_dir / f"{key}.json"

    def _read_cache(self, key: str) -> dict | list | None:
        path = self._cache_path(key)
        if not path.exists():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            cached_at = data.get("_cached_at", 0)
            ttl = self.config.cache_ttl_hours * 3600
            if time.time() - cached_at > ttl:
                path.unlink(missing_ok=True)
                return None
            return data.get("payload")
        except (json.JSONDecodeError, KeyError):
            path.unlink(missing_ok=True)
            return None

    def _write_cache(self, key: str, payload: Any) -> None:
        data = {"_cached_at": time.time(), "payload": payload}
        self._cache_path(key).write_text(
            json.dumps(data, default=str), encoding="utf-8"
        )

    # ── HTTP ───────────────────────────────────────────────────────────

    def _get(self, endpoint: str, params: dict[str, Any] | None = None) -> Any:
        """GET with retry, backoff, and caching."""
        params = params or {}
        params.setdefault("api-version", self.API_VERSION)

        cache_key = self._cache_key(endpoint, params)
        cached = self._read_cache(cache_key)
        if cached is not None:
            if self.verbose:
                print(f"    [cache hit] {endpoint}")
            return cached

        url = f"{self._repo_url}/{endpoint}" if not endpoint.startswith("http") else endpoint

        for attempt in range(self.MAX_RETRIES):
            try:
                resp = self.client.get(url, params=params)

                if resp.status_code == 429:
                    retry_after = float(resp.headers.get("Retry-After", self.BASE_BACKOFF * (2 ** attempt)))
                    if self.verbose:
                        print(f"    [429] Rate limited, retrying in {retry_after:.1f}s...")
                    time.sleep(retry_after)
                    continue

                resp.raise_for_status()
                result = resp.json()
                self._write_cache(cache_key, result)
                return result

            except httpx.HTTPStatusError as e:
                if e.response.status_code == 401:
                    raise AdoAuthError(
                        "ADO authentication failed. Check your PAT (AZURE_DEVOPS_EXT_PAT)."
                    ) from e
                if e.response.status_code == 404:
                    raise AdoNotFoundError(
                        f"Resource not found: {url}"
                    ) from e
                if attempt == self.MAX_RETRIES - 1:
                    raise
                time.sleep(self.BASE_BACKOFF * (2 ** attempt))

            except httpx.RequestError as e:
                if attempt == self.MAX_RETRIES - 1:
                    raise AdoConnectionError(f"Failed to connect to ADO: {e}") from e
                time.sleep(self.BASE_BACKOFF * (2 ** attempt))

        raise AdoConnectionError(f"Max retries exceeded for {endpoint}")

    # ── Pull Requests ──────────────────────────────────────────────────

    def list_pull_requests(
        self,
        status: str = "completed",
        target_branch: str = "refs/heads/main",
        since: datetime | None = None,
        max_results: int = 1000,
    ) -> list[PullRequest]:
        """List pull requests with pagination.

        Args:
            status: PR status filter ("completed", "active", "abandoned", "all")
            target_branch: Target branch filter
            since: Only include PRs created after this date
            max_results: Maximum total PRs to fetch
        """
        all_prs: list[PullRequest] = []
        skip = 0
        top = min(100, max_results)  # ADO max page size

        while len(all_prs) < max_results:
            params: dict[str, Any] = {
                "searchCriteria.status": status,
                "searchCriteria.targetRefName": target_branch,
                "$top": top,
                "$skip": skip,
            }

            data = self._get("pullrequests", params)
            prs_page = data.get("value", [])

            if not prs_page:
                break

            for pr_data in prs_page:
                pr = self._parse_pull_request(pr_data)
                # Filter by date — use closed_date if available (PR may have
                # been created before the window but completed within it).
                # ADO sorts by closed_date desc but ordering is not strict,
                # so we must scan all pages.
                check_date = pr.closed_date or pr.creation_date
                if since and check_date < since:
                    continue
                all_prs.append(pr)

                if len(all_prs) >= max_results:
                    break

            if len(prs_page) < top:
                break  # No more pages

            skip += top

        if self.verbose:
            print(f"    Fetched {len(all_prs)} pull requests")

        return all_prs

    def get_pr_threads(self, pr_id: int) -> list[ReviewThread]:
        """Fetch all comment threads for a PR."""
        data = self._get(f"pullrequests/{pr_id}/threads")
        threads = []

        for thread_data in data.get("value", []):
            thread = self._parse_thread(thread_data, pr_id)
            threads.append(thread)

        return threads

    def get_file_content(self, path: str, version: str = "main") -> str | None:
        """Fetch file content from the repo (e.g., for FoundationTools CppGuidelines)."""
        params: dict[str, Any] = {
            "path": path,
            "versionDescriptor.version": version,
            "versionDescriptor.versionType": "branch",
            "api-version": self.API_VERSION,
        }

        try:
            url = f"{self._repo_url}/items"
            resp = self.client.get(url, params=params)
            resp.raise_for_status()
            return resp.text
        except httpx.HTTPError:
            return None

    # ── Parsing helpers ────────────────────────────────────────────────

    def _parse_pull_request(self, data: dict) -> PullRequest:
        reviewers = []
        for r in data.get("reviewers", []):
            name = r.get("displayName", r.get("uniqueName", ""))
            if name:
                reviewers.append(name)

        return PullRequest(
            pr_id=data["pullRequestId"],
            title=data.get("title", ""),
            description=data.get("description", ""),
            status=data.get("status", ""),
            created_by=data.get("createdBy", {}).get("displayName", ""),
            creation_date=_parse_date(data.get("creationDate", "")),
            closed_date=_parse_date(data.get("closedDate")) if data.get("closedDate") else None,
            source_branch=data.get("sourceRefName", ""),
            target_branch=data.get("targetRefName", ""),
            reviewers=reviewers,
        )

    def _parse_thread(self, data: dict, pr_id: int) -> ReviewThread:
        # Thread-level context (file path, line number)
        ctx = data.get("threadContext", {}) or {}
        file_path = ctx.get("filePath", "")
        line_num = 0
        if right_pos := ctx.get("rightFileEnd"):
            line_num = right_pos.get("line", 0)
        elif right_pos := ctx.get("rightFileStart"):
            line_num = right_pos.get("line", 0)

        comments = []
        for c in data.get("comments", []):
            comment = ReviewComment(
                comment_id=c.get("id", 0),
                thread_id=data.get("id", 0),
                pr_id=pr_id,
                author=c.get("author", {}).get("displayName", ""),
                content=c.get("content", ""),
                comment_type=c.get("commentType", "text"),
                published_date=_parse_date(c.get("publishedDate")) if c.get("publishedDate") else None,
                file_path=file_path,
                line_number=line_num,
            )
            comments.append(comment)

        return ReviewThread(
            thread_id=data.get("id", 0),
            pr_id=pr_id,
            status=data.get("status", "unknown"),
            comments=comments,
            file_path=file_path,
            line_number=line_num,
        )


# ── Exceptions ─────────────────────────────────────────────────────

class AdoError(Exception):
    """Base ADO error."""


class AdoAuthError(AdoError):
    """Authentication error (bad PAT)."""


class AdoNotFoundError(AdoError):
    """Resource not found."""


class AdoConnectionError(AdoError):
    """Network / connection error."""


# ── Helpers ────────────────────────────────────────────────────────

def _parse_date(value: str | None) -> datetime:
    """Parse ADO date string to datetime."""
    if not value:
        return datetime.min.replace(tzinfo=timezone.utc)
    # ADO returns ISO 8601 with variable-length fractional seconds (5-7 digits)
    value = value.rstrip("Z")
    # Normalize fractional seconds to exactly 6 digits for %f
    if "." in value:
        base, frac = value.rsplit(".", 1)
        frac = frac[:6].ljust(6, "0")  # Truncate or pad to 6 digits
        value = f"{base}.{frac}"
    for fmt in ("%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(value, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return datetime.min.replace(tzinfo=timezone.utc)
