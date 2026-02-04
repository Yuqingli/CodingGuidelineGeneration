"""Tests for pattern_matcher module."""

from pathlib import Path

from rgguide.parsing.pattern_matcher import (
    classify_naming,
    detect_header_guard,
    find_gtest_macros,
    find_hresult_usage,
    find_log_macros,
    find_smart_pointer_usage,
)


def test_classify_naming():
    assert classify_naming("snake_case_var") == "snake_case"
    assert classify_naming("PascalCaseClass") == "PascalCase"
    assert classify_naming("IInterface") == "interface_prefix"
    assert classify_naming("UPPER_SNAKE") == "UPPER_SNAKE_CASE"
    assert classify_naming("member_var_") == "trailing_underscore"
    assert classify_naming("camelCase") == "camelCase"


def test_find_log_macros(sample_logging_cpp: Path):
    content = sample_logging_cpp.read_text()
    macros = find_log_macros(content)
    assert len(macros) >= 4
    macro_names = {m[1] for m in macros}
    assert "LOG_INFO" in macro_names
    assert "LOG_DEBUG" in macro_names
    assert "LOG_WARN" in macro_names
    assert "LOG_ERROR" in macro_names


def test_detect_header_guard_pragma(sample_interface_h: Path):
    content = sample_interface_h.read_text()
    assert detect_header_guard(content) == "pragma_once"


def test_detect_header_guard_ifndef():
    content = "#ifndef MY_HEADER_H\n#define MY_HEADER_H\n// code\n#endif"
    assert detect_header_guard(content) == "ifndef"


def test_detect_header_guard_none():
    content = "// no guard\nclass Foo {};"
    assert detect_header_guard(content) == "none"


def test_find_hresult_usage(sample_error_cpp: Path):
    content = sample_error_cpp.read_text()
    results = find_hresult_usage(content)
    assert len(results) >= 3
    patterns = {r[1] for r in results}
    assert "HRESULT" in patterns
    assert "S_OK" in patterns


def test_find_smart_pointer_usage(sample_test_cpp: Path):
    content = sample_test_cpp.read_text()
    results = find_smart_pointer_usage(content)
    assert len(results) >= 1
    types = {r[1] for r in results}
    assert "std::make_unique" in types


def test_find_gtest_macros(sample_test_cpp: Path):
    content = sample_test_cpp.read_text()
    macros = find_gtest_macros(content)
    assert len(macros) >= 4
    names = {m[1] for m in macros}
    assert "TEST_F" in names
    assert "TEST" in names
    assert "EXPECT_TRUE" in names or "EXPECT_FALSE" in names
