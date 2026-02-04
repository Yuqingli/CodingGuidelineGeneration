"""Tests for ADO client with mocked HTTP responses."""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from rgguide.miners.ado_client import (
    AdoClient,
    AdoConfig,
    AdoAuthError,
    AdoNotFoundError,
    PullRequest,
    ReviewThread,
    _parse_date,
)


@pytest.fixture
def ado_config(tmp_path: Path) -> AdoConfig:
    return AdoConfig(
        org="msdata.visualstudio.com",
        project="Database Systems",
        repo="RgManager",
        pat="fake-pat-for-testing",
        cache_dir=tmp_path / ".cache",
    )


@pytest.fixture
def sample_pr_response() -> dict:
    return {
        "value": [
            {
                "pullRequestId": 12345,
                "title": "Fix memory leak in coordinator",
                "description": "Fixes a leak in shared_ptr handling",
                "status": "completed",
                "createdBy": {"displayName": "Alice", "uniqueName": "alice@example.com"},
                "creationDate": "2026-01-15T10:30:00Z",
                "closedDate": "2026-01-16T14:00:00Z",
                "sourceRefName": "refs/heads/fix/memory-leak",
                "targetRefName": "refs/heads/main",
                "reviewers": [
                    {"displayName": "Bob"},
                    {"displayName": "Charlie"},
                ],
            },
            {
                "pullRequestId": 12346,
                "title": "Add otel tracing to scheduler",
                "description": "",
                "status": "completed",
                "createdBy": {"displayName": "Bob"},
                "creationDate": "2026-01-20T09:00:00Z",
                "closedDate": "2026-01-21T11:00:00Z",
                "sourceRefName": "refs/heads/feature/otel-scheduler",
                "targetRefName": "refs/heads/main",
                "reviewers": [],
            },
        ],
        "count": 2,
    }


@pytest.fixture
def sample_threads_response() -> dict:
    return {
        "value": [
            {
                "id": 100,
                "status": "fixed",
                "threadContext": {
                    "filePath": "/rgmanager/rgserver/coordinator/src/coordinator.cpp",
                    "rightFileStart": {"line": 42},
                    "rightFileEnd": {"line": 45},
                },
                "comments": [
                    {
                        "id": 1001,
                        "author": {"displayName": "Bob"},
                        "content": "This should use unique_ptr instead of shared_ptr since ownership is not shared here.",
                        "commentType": "text",
                        "publishedDate": "2026-01-15T12:00:00Z",
                    },
                    {
                        "id": 1002,
                        "author": {"displayName": "Alice"},
                        "content": "Good catch, fixed.",
                        "commentType": "text",
                        "publishedDate": "2026-01-15T13:00:00Z",
                    },
                ],
            },
            {
                "id": 101,
                "status": "active",
                "threadContext": None,
                "comments": [
                    {
                        "id": 1003,
                        "author": {"displayName": "Charlie"},
                        "content": "Nice work overall!",
                        "commentType": "text",
                    },
                ],
            },
            {
                "id": 102,
                "status": "fixed",
                "threadContext": {
                    "filePath": "/rgmanager/util/string_util/src/string_util.cpp",
                },
                "comments": [
                    {
                        "id": 1004,
                        "author": {"displayName": "Pipeline Bot"},
                        "content": "Build succeeded",
                        "commentType": "system",
                    },
                ],
            },
        ],
        "count": 3,
    }


class TestParseDate:
    def test_iso_with_fractional(self):
        dt = _parse_date("2026-01-15T10:30:00.123456")
        assert dt.year == 2026
        assert dt.month == 1
        assert dt.hour == 10

    def test_iso_with_z(self):
        dt = _parse_date("2026-01-15T10:30:00Z")
        assert dt.tzinfo == timezone.utc

    def test_none_returns_min(self):
        dt = _parse_date(None)
        assert dt == datetime.min.replace(tzinfo=timezone.utc)

    def test_empty_returns_min(self):
        dt = _parse_date("")
        assert dt == datetime.min.replace(tzinfo=timezone.utc)


class TestAdoClientCache:
    def test_cache_write_and_read(self, ado_config: AdoConfig):
        client = AdoClient(ado_config)
        key = client._cache_key("test-endpoint", {"a": 1})
        client._write_cache(key, {"data": "hello"})
        result = client._read_cache(key)
        assert result == {"data": "hello"}

    def test_cache_expired(self, ado_config: AdoConfig):
        ado_config.cache_ttl_hours = 0  # Immediate expiry
        client = AdoClient(ado_config)
        key = client._cache_key("test-endpoint", {"a": 1})

        # Write cache with timestamp in the past
        path = client._cache_path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {"_cached_at": time.time() - 3600, "payload": {"data": "old"}}
        path.write_text(json.dumps(data))

        result = client._read_cache(key)
        assert result is None

    def test_cache_deterministic_key(self, ado_config: AdoConfig):
        client = AdoClient(ado_config)
        key1 = client._cache_key("endpoint", {"b": 2, "a": 1})
        key2 = client._cache_key("endpoint", {"a": 1, "b": 2})
        assert key1 == key2  # Sorted keys = same hash


class TestAdoClientParsing:
    def test_parse_pull_request(self, ado_config: AdoConfig, sample_pr_response: dict):
        client = AdoClient(ado_config)
        pr = client._parse_pull_request(sample_pr_response["value"][0])
        assert isinstance(pr, PullRequest)
        assert pr.pr_id == 12345
        assert pr.title == "Fix memory leak in coordinator"
        assert pr.created_by == "Alice"
        assert pr.reviewers == ["Bob", "Charlie"]
        assert pr.creation_date.year == 2026

    def test_parse_thread(self, ado_config: AdoConfig, sample_threads_response: dict):
        client = AdoClient(ado_config)
        thread = client._parse_thread(sample_threads_response["value"][0], pr_id=12345)
        assert isinstance(thread, ReviewThread)
        assert thread.thread_id == 100
        assert thread.status == "fixed"
        assert thread.file_path == "/rgmanager/rgserver/coordinator/src/coordinator.cpp"
        assert thread.line_number == 45
        assert len(thread.comments) == 2
        assert thread.comments[0].author == "Bob"
        assert "unique_ptr" in thread.comments[0].content

    def test_parse_thread_no_context(self, ado_config: AdoConfig, sample_threads_response: dict):
        client = AdoClient(ado_config)
        thread = client._parse_thread(sample_threads_response["value"][1], pr_id=12345)
        assert thread.file_path == ""
        assert thread.line_number == 0
