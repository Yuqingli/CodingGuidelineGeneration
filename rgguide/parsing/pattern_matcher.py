"""Regex-based pattern matching utilities for C++ patterns."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class PatternMatch:
    """A single pattern match in a file."""

    pattern_name: str
    line: int
    match_text: str
    file_path: Path


# ---- Naming convention patterns ----

SNAKE_CASE = re.compile(r"^[a-z][a-z0-9_]*$")
PASCAL_CASE = re.compile(r"^[A-Z][a-zA-Z0-9]*$")
CAMEL_CASE = re.compile(r"^[a-z][a-zA-Z0-9]*$")
UPPER_SNAKE = re.compile(r"^[A-Z][A-Z0-9_]*$")
TRAILING_UNDERSCORE = re.compile(r"^[a-z_][a-z0-9_]*_$")
INTERFACE_PREFIX = re.compile(r"^I[A-Z][a-zA-Z0-9]*$")


def classify_naming(name: str) -> str:
    """Classify a name into a naming convention."""
    if INTERFACE_PREFIX.match(name):
        return "interface_prefix"
    if UPPER_SNAKE.match(name) and len(name) > 1:
        return "UPPER_SNAKE_CASE"
    if PASCAL_CASE.match(name):
        return "PascalCase"
    if TRAILING_UNDERSCORE.match(name):
        return "trailing_underscore"
    if SNAKE_CASE.match(name):
        return "snake_case"
    if CAMEL_CASE.match(name):
        return "camelCase"
    return "other"


# ---- Logging patterns ----

LOG_MACRO_PATTERN = re.compile(
    r"\b(LOG_(?:INFO|WARN|WARNING|ERROR|DEBUG|TRACE|FATAL|VERBOSE)"
    r"|TRACE_(?:INFO|WARN|ERROR|VERBOSE|DEBUG)"
    r"|(?:SPDLOG|spdlog)_(?:info|warn|error|debug|trace)"
    r"|printf|fprintf|std::cerr|std::cout"
    r"|OutputDebugString[AW]?)\b",
    re.IGNORECASE,
)

LOG_LEVEL_PATTERN = re.compile(
    r"\b(info|warn(?:ing)?|error|debug|trace|fatal|verbose|critical)\b",
    re.IGNORECASE,
)


def find_log_macros(content: str) -> list[tuple[int, str]]:
    """Find logging macro invocations. Returns list of (line_number, macro_name)."""
    results = []
    for i, line in enumerate(content.splitlines(), 1):
        for match in LOG_MACRO_PATTERN.finditer(line):
            results.append((i, match.group(1)))
    return results


# ---- Header guard patterns ----

PRAGMA_ONCE = re.compile(r"^\s*#\s*pragma\s+once\s*$", re.MULTILINE)
IFNDEF_GUARD = re.compile(
    r"^\s*#\s*ifndef\s+(\w+)\s*\n\s*#\s*define\s+\1\s*$",
    re.MULTILINE,
)


def detect_header_guard(content: str) -> str:
    """Detect header guard style: 'pragma_once', 'ifndef', 'both', or 'none'."""
    has_pragma = bool(PRAGMA_ONCE.search(content))
    has_ifndef = bool(IFNDEF_GUARD.search(content))

    if has_pragma and has_ifndef:
        return "both"
    if has_pragma:
        return "pragma_once"
    if has_ifndef:
        return "ifndef"
    return "none"


# ---- HRESULT patterns ----

HRESULT_PATTERN = re.compile(
    r"\b(HRESULT|FAILED|SUCCEEDED|S_OK|E_FAIL|E_INVALIDARG|E_OUTOFMEMORY"
    r"|E_POINTER|E_UNEXPECTED|E_NOTIMPL|E_ACCESSDENIED)\b"
)

HRESULT_CHECK_PATTERN = re.compile(
    r"\b(FAILED|SUCCEEDED|RETURN_IF_FAILED|THROW_IF_FAILED|IF_FAILED_RETURN)\s*\(",
)


def find_hresult_usage(content: str) -> list[tuple[int, str]]:
    """Find HRESULT-related patterns. Returns list of (line_number, pattern)."""
    results = []
    for i, line in enumerate(content.splitlines(), 1):
        for match in HRESULT_PATTERN.finditer(line):
            results.append((i, match.group(1)))
    return results


# ---- Smart pointer patterns ----

SMART_PTR_PATTERN = re.compile(
    r"\b(std::unique_ptr|std::shared_ptr|std::weak_ptr|std::make_unique|std::make_shared"
    r"|std::move|ComPtr)\b"
)

RAW_NEW_DELETE = re.compile(r"\b(new\s+\w|delete\s+\w|delete\s*\[)")


def find_smart_pointer_usage(content: str) -> list[tuple[int, str]]:
    """Find smart pointer usage. Returns list of (line_number, type)."""
    results = []
    for i, line in enumerate(content.splitlines(), 1):
        for match in SMART_PTR_PATTERN.finditer(line):
            results.append((i, match.group(1)))
    return results


def find_raw_new_delete(content: str) -> list[tuple[int, str]]:
    """Find raw new/delete usage. Returns list of (line_number, match)."""
    results = []
    for i, line in enumerate(content.splitlines(), 1):
        for match in RAW_NEW_DELETE.finditer(line):
            results.append((i, match.group(0).strip()))
    return results


# ---- GTest patterns ----

GTEST_MACRO = re.compile(
    r"\b(TEST|TEST_F|TEST_P|EXPECT_\w+|ASSERT_\w+|TYPED_TEST|INSTANTIATE_TEST_SUITE_P)\s*\("
)

GMOCK_PATTERN = re.compile(r"\b(MOCK_METHOD\d?|EXPECT_CALL|ON_CALL|NiceMock|StrictMock)\b")


def find_gtest_macros(content: str) -> list[tuple[int, str]]:
    """Find GTest macro usage."""
    results = []
    for i, line in enumerate(content.splitlines(), 1):
        for match in GTEST_MACRO.finditer(line):
            results.append((i, match.group(1)))
    return results
