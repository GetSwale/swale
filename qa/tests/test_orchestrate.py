"""
tests/qa/test_orchestrate.py

Unit tests for qa_orchestrate.py.

Covers find_php_files and PHP exclusion logic — no real subprocess calls.

LIBRARY UPGRADE NOTE: When adding pytest, replace TestCase with plain
functions and use tmp_path fixture for temp directories.
"""

import pytest
from pathlib import Path
from opencode_pipelines.qa import orchestrate as m

def _make(tmp_path: Path, *rel_paths: str) -> None:
    for p in rel_paths:
        full = tmp_path / p
        full.parent.mkdir(parents=True, exist_ok=True)
        full.touch()

def test_finds_simple_php_file(tmp_path: Path) -> None:
    _make(tmp_path, "src/Foo.php")
    result = m.find_php_files(tmp_path)
    assert [f.name for f in result] == ["Foo.php"]

def test_finds_multiple_files_sorted(tmp_path: Path) -> None:
    _make(tmp_path, "src/B.php", "src/A.php", "src/C.php")
    result = m.find_php_files(tmp_path)
    assert [f.name for f in result] == ["A.php", "B.php", "C.php"]

def test_excludes_tests_directory(tmp_path: Path) -> None:
    _make(tmp_path, "src/Foo.php", "tests/FooTest.php")
    result = m.find_php_files(tmp_path)
    names = [f.name for f in result]
    assert "Foo.php" in names
    assert "FooTest.php" not in names

def test_excludes_Tests_directory(tmp_path: Path) -> None:
    _make(tmp_path, "src/Foo.php", "Tests/FooTest.php")
    result = m.find_php_files(tmp_path)
    names = [f.name for f in result]
    assert "FooTest.php" not in names

def test_excludes_vendor_directory(tmp_path: Path) -> None:
    _make(tmp_path, "src/Foo.php", "vendor/lib/Bar.php")
    result = m.find_php_files(tmp_path)
    names = [f.name for f in result]
    assert "Bar.php" not in names

def test_excludes_node_modules(tmp_path: Path) -> None:
    _make(tmp_path, "src/Foo.php", "node_modules/pkg/Baz.php")
    result = m.find_php_files(tmp_path)
    names = [f.name for f in result]
    assert "Baz.php" not in names

def test_excludes_opencode_directory(tmp_path: Path) -> None:
    _make(tmp_path, "src/Foo.php", ".opencode/scripts/Helper.php")
    result = m.find_php_files(tmp_path)
    names = [f.name for f in result]
    assert "Helper.php" not in names

def test_returns_empty_for_empty_directory(tmp_path: Path) -> None:
    result = m.find_php_files(tmp_path)
    assert result == []

def test_finds_nested_php_files(tmp_path: Path) -> None:
    _make(tmp_path, "src/Service/Deep/Foo.php", "src/Bar.php")
    result = m.find_php_files(tmp_path)
    assert len(result) == 2

def test_ignores_non_php_files(tmp_path: Path) -> None:
    _make(tmp_path, "src/Foo.php", "src/README.md", "src/style.css")
    result = m.find_php_files(tmp_path)
    assert [f.name for f in result] == ["Foo.php"]

class TestPhpExcludeSet:
    """Verify the PHP_EXCLUDE constant covers the expected names."""

    def test_excludes_contains_tests(self) -> None:
        assert "tests" in m.PHP_EXCLUDE

    def test_excludes_contains_Tests(self) -> None:
        assert "Tests" in m.PHP_EXCLUDE

    def test_excludes_contains_vendor(self) -> None:
        assert "vendor" in m.PHP_EXCLUDE

    def test_excludes_contains_node_modules(self) -> None:
        assert "node_modules" in m.PHP_EXCLUDE

    def test_excludes_contains_opencode(self) -> None:
        assert ".opencode" in m.PHP_EXCLUDE
