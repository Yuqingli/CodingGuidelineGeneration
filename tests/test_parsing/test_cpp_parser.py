"""Tests for cpp_parser module."""

from pathlib import Path

import pytest

from rgguide.parsing.cpp_parser import CppParser


@pytest.fixture
def parser():
    return CppParser()


def test_parse_extracts_classes(parser: CppParser, sample_naming_cpp: Path):
    result = parser.parse_file(sample_naming_cpp)
    assert result.success
    class_names = {c.name for c in result.classes}
    assert "ResourcePolicy" in class_names
    assert "IResourceProvider" in class_names


def test_parse_extracts_functions(parser: CppParser, sample_naming_cpp: Path):
    result = parser.parse_file(sample_naming_cpp)
    assert result.success
    func_names = {f.name for f in result.functions}
    assert "process_resource_request" in func_names


def test_parse_extracts_includes(parser: CppParser, sample_naming_cpp: Path):
    result = parser.parse_file(sample_naming_cpp)
    assert result.success
    include_paths = {i.path for i in result.includes}
    assert "string" in include_paths
    assert "memory" in include_paths


def test_parse_extracts_namespaces(parser: CppParser, sample_naming_cpp: Path):
    result = parser.parse_file(sample_naming_cpp)
    assert result.success
    assert len(result.namespaces) >= 1


def test_parse_extracts_try_catch(parser: CppParser, sample_error_cpp: Path):
    result = parser.parse_file(sample_error_cpp)
    assert result.success
    assert len(result.try_catches) >= 1


def test_parse_detects_interfaces(parser: CppParser, sample_interface_h: Path):
    result = parser.parse_file(sample_interface_h)
    assert result.success
    class_names = {c.name for c in result.classes}
    assert "IReactor" in class_names
    assert "IRequestCoordinator" in class_names
    # Non-interface class
    assert "ScopedHandle" in class_names


def test_parse_handles_missing_file(parser: CppParser, tmp_path: Path):
    result = parser.parse_file(tmp_path / "nonexistent.cpp")
    assert not result.success
    assert len(result.parse_errors) > 0
