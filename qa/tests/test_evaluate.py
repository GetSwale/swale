#!/usr/bin/env python3
"""Unit tests for the evaluate module."""

import sys
from pathlib import Path

import pytest



from opencode_pipelines.qa.steps.evaluate import (
    TestResult as _TestResult,
    extract_summary_info,
    parse_failure_entry,
    parse_log,
    parse_unit_log,
    parse_kernel_log,
    extract_module_from_test_name,
    extract_filename_from_test_name,
    serialize_results,
    _module_root_from_php,
)


class TestExtractSummaryInfo:
    """Test extraction of PHPUnit summary info."""

    def test_valid_summary(self):
        """Test parsing valid PHPUnit summary."""
        log_text = r"""Tests: 2, Assertions: 4, Errors: 0, Time: 0.1s

There were 2 tests:
1) Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest::testAdd
"""
        tests, assertions, errors = extract_summary_info(log_text)
        assert tests == 2
        assert assertions == 4
        assert errors == 0

    def test_missing_summary(self):
        """Test handling missing summary line."""
        log_text = """Time: 0.1s

There were 2 tests:
"""
        with pytest.raises(ValueError, match="Unable to find PHPUnit summary section"):
            extract_summary_info(log_text)


class TestParseFailureEntry:
    """Test parsing individual test failure entries."""

    def test_successful_parse(self):
        """Test parsing a failure entry."""
        log_text = r"""1) Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest::testAdd
Failed asserting that 3 is equal to 4.
at /var/www/html/web/modules/custom/qa_pipe_test/src/Service/Adder.php:42 in Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest->testAdd

"""
        result = parse_failure_entry(log_text, 1, r"Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest::testAdd")

        assert result is not None
        assert result.name == "Drupal\\Tests\\qa_pipe_test\\Unit\\Service\\AdderTest::testAdd"
        assert result.state == "ERROR"
        assert result.category == "Unit"
        assert result.module == "qa_pipe_test"

    def test_empty_log(self):
        """Test handling empty log."""
        result = parse_failure_entry("", 1, "Test::test")
        assert result is None

    def test_no_match(self):
        """Test when test_name is not found."""
        log_text = """1) SomeTest::testSomething
This is a test log

"""
        result = parse_failure_entry(log_text, 1, "OtherTest::test")
        assert result is None


class TestParseLog:
    """Test parsing log files with unified parse_log function."""

    @pytest.mark.parametrize("category,log_file", [
        ("Unit", "phpunit-unit.log"),
        ("Kernel", "phpunit-kernel.log"),
    ])
    def test_valid_log(self, tmp_path: Path, category: str, log_file: str):
        """Test parsing valid log for both Unit and Kernel categories."""
        log_text = rf"""Tests: 1, Assertions: 2, Errors: 1, Time: 0.1s

There was 1 error:
1) Drupal\Tests\qa_pipe_test\{category}\Service\AdderTest::testAdd
UnexpectedValueException: Invalid value
at /var/www/html/web/modules/custom/qa_pipe_test/src/Service/Adder.php:42 in AdderTest->testAdd

There were 2 tests:
1) Drupal\Tests\qa_pipe_test\{category}\Service\AdderTest::testAdd
2) SomeOtherTest::testSomething
"""
        log_path = tmp_path / log_file
        log_path.write_text(log_text)

        tests, assertions, errors, results = parse_log(log_path, category)

        assert tests == 1
        assert assertions == 2
        assert errors == 1
        assert len(results) == 1

        result = results[0]
        assert result.name == f"Drupal\\Tests\\qa_pipe_test\\{category}\\Service\\AdderTest::testAdd"
        assert result.state == "ERROR"
        assert result.category == category

    @pytest.mark.parametrize("category", ["Unit", "Kernel"])
    def test_nonexistent_file(self, category: str):
        """Test handling nonexistent file for both categories."""
        tests, assertions, errors, results = parse_log(Path("/nonexistent/log.log"), category)
        assert tests == 0
        assert assertions == 0
        assert errors == 0
        assert len(results) == 0


class TestParseUnitLog:
    """Test parsing unit test logs via parse_unit_log wrapper."""

    def test_valid_log(self, tmp_path: Path):
        """Test parsing valid unit log."""
        log_text = """Tests: 1, Assertions: 2, Errors: 1, Time: 0.1s

There was 1 error:
1) Drupal\\Tests\\qa_pipe_test\\Unit\\Service\\AdderTest::testAdd
UnexpectedValueException: Invalid value
at /var/www/html/web/modules/custom/qa_pipe_test/src/Service/Adder.php:42 in AdderTest->testAdd

There were 2 tests:
1) Drupal\\Tests\\qa_pipe_test\\Unit\\Service\\AdderTest::testAdd
2) SomeOtherTest::testSomething
"""
        log_path = tmp_path / "phpunit-unit.log"
        log_path.write_text(log_text)

        tests, assertions, errors, results = parse_unit_log(log_path)

        assert tests == 1
        assert assertions == 2
        assert errors == 1
        assert len(results) == 1

        result = results[0]
        assert result.name == r"Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest::testAdd"
        assert result.state == "ERROR"
        assert result.category == "Unit"

    def test_nonexistent_file(self):
        """Test handling nonexistent file."""
        tests, assertions, errors, results = parse_unit_log(Path("/nonexistent/log.log"))
        assert tests == 0
        assert assertions == 0
        assert errors == 0
        assert len(results) == 0


class TestParseKernelLog:
    """Test parsing kernel test logs via parse_kernel_log wrapper."""

    def test_valid_log(self, tmp_path: Path):
        """Test parsing valid kernel log."""
        log_text = r"""Tests: 1, Assertions: 2, Errors: 1, Time: 0.1s

There was 1 error:
1) Drupal\Tests\qa_pipe_test\Kernel\Service\AdderTest::testAdd
UnexpectedValueException: Invalid value
at /var/www/html/web/modules/custom/qa_pipe_test/src/Service/Adder.php:42 in AdderTest->testAdd

There were 2 tests:
1) Drupal\Tests\qa_pipe_test\Kernel\Service\AdderTest::testAdd
2) SomeOtherTest::testSomething
"""
        log_path = tmp_path / "phpunit-kernel.log"
        log_path.write_text(log_text)

        tests, assertions, errors, results = parse_kernel_log(log_path)

        assert tests == 1
        assert assertions == 2
        assert errors == 1
        assert len(results) == 1

        result = results[0]
        assert result.name == r"Drupal\Tests\qa_pipe_test\Kernel\Service\AdderTest::testAdd"
        assert result.state == "ERROR"
        assert result.category == "Kernel"

    def test_nonexistent_file(self):
        """Test handling nonexistent file."""
        tests, assertions, errors, results = parse_kernel_log(Path("/nonexistent/log.log"))
        assert tests == 0
        assert assertions == 0
        assert errors == 0
        assert len(results) == 0


class TestExtractModuleFromTestName:
    """Test extracting module name from test names."""

    def test_valid_module(self):
        """Test extracting valid module name."""
        test_name = r"Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest"
        module = extract_module_from_test_name(test_name)
        assert module == "qa_pipe_test"

    def test_no_module(self):
        """Test when no module is found."""
        test_name = "Some\\Random\\Test"
        module = extract_module_from_test_name(test_name)
        assert module is None

    def test_kernel_test(self):
        """Test extracting module from kernel test."""
        test_name = r"Drupal\Tests\qa_pipe_test\Kernel\Service\AdderTest"
        module = extract_module_from_test_name(test_name)
        assert module == "qa_pipe_test"


class TestExtractFilenameFromTestName:
    """Test extracting filename from test names."""

    def test_valid_filename(self):
        """Test extracting valid filename."""
        test_name = r"Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest"
        filename = extract_filename_from_test_name(test_name)
        assert filename == r"Service\AdderTest"

    def test_no_filename(self):
        """Test when no filename is found."""
        test_name = r"UnknownTest"
        filename = extract_filename_from_test_name(test_name)
        assert filename is None

    def test_kernel_filename(self):
        """Test extracting filename from kernel test."""
        test_name = r"Drupal\Tests\qa_pipe_test\Kernel\Service\AdderTest"
        filename = extract_filename_from_test_name(test_name)
        assert filename == r"Service\AdderTest"


class TestSerializeResults:
    """Test serializing results to JSON."""

    def test_basic_serialization(self):
        """Test basic serialization with no results."""
        results = []
        exit_code = 0
        json_output = serialize_results(results, exit_code)

        assert json_output["exit_code"] == 0
        assert json_output["test_type"] == "Mixed"
        assert json_output["results"] == []
        assert "timestamp" in json_output

    def test_with_results(self):
        """Test serialization with results."""
        results = [
            _TestResult(
                name="Test1",
                state="PASSED",
                category="Unit",
                file_path=None,
                module=None,
                assertion_count=2,
                message=None,
                line=None,
                details=None,
                status="OK",
            )
        ]
        exit_code = 0
        json_output = serialize_results(results, exit_code)

        assert json_output["exit_code"] == 0
        assert len(json_output["results"]) == 1
        assert "test_type" in json_output

    def test_class_name_extraction(self):
        """Test class name extraction from results."""
        results = [
            _TestResult(
                name=r"Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest::testAdd",
                state="PASSED",
                category="Unit",
                file_path="AdderTest.php",
                module="qa_pipe_test",
                assertion_count=1,
                message=None,
                line=None,
                details=None,
                status="OK",
            )
        ]
        json_output = serialize_results(results, 0)

        assert json_output["class_name"] == r"Service\AdderTest"


class TestModuleRootExtraction:
    """Test extracting module root from PHP file path."""

    def test_absolute_path(self):
        """Test absolute path extraction."""
        project_root = Path("/var/www/html")
        php_file = project_root / "web/modules/custom" / "test_module" / "src" / "Service.php"
        root = _module_root_from_php(php_file, project_root)
        assert root == "web/modules/custom/test_module"

    def test_relative_path(self):
        """Test relative path extraction."""
        project_root = Path("/var/www/html")
        php_file = Path("web/modules/custom/test_module/src/Service.php")
        root = _module_root_from_php(php_file, project_root)
        assert root == "web/modules/custom/test_module"

    def test_no_match(self):
        """Test when path doesn't match pattern."""
        project_root = Path("/var/www/html")
        php_file = project_root / "src" / "Service.php"
        root = _module_root_from_php(php_file, project_root)
        assert root is None


class TestIntegration:
    """Integration tests for the evaluator."""

    def test_full_log_parsing(self, tmp_path: Path):
        """Test full log parsing with various scenarios."""
        log_text = r"""Tests: 3, Assertions: 5, Errors: 1, Time: 0.5s

There was 1 error:
1) Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest::testAdd
Failed asserting that 3 is equal to 4.
at /var/www/html/web/modules/custom/qa_pipe_test/src/Service/Adder.php:42

There were 2 tests:
1) Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest::testAdd
2) Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest::testSubtract
"""
        log_path = tmp_path / "full_test.log"
        log_path.write_text(log_text)

        tests, assertions, errors, results = parse_unit_log(log_path)

        assert tests == 3
        assert assertions == 5
        assert errors == 1
        assert len(results) == 1

        result = results[0]
        assert result.name == r"Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest::testAdd"
        assert result.state == "ERROR"
        assert result.module == "qa_pipe_test"
        assert result.file_path == r"Service\AdderTest"

    def test_json_validation(self):
        """Test JSON output validation."""
        results = [
            _TestResult(
                name="Test1::testMethod",
                state="PASSED",
                category="Unit",
                file_path="Test1.php",
                module="test_module",
                assertion_count=1,
                message=None,
                line=None,
                details=None,
                status="OK",
            )
        ]

        json_output = serialize_results(results, 0)

        assert isinstance(json_output, dict)
        assert "exit_code" in json_output
        assert "class_name" in json_output
        assert "run_directory" in json_output
        assert "test_type" in json_output
        assert "timestamp" in json_output
        assert "results" in json_output

        assert isinstance(json_output["exit_code"], int)
        assert isinstance(json_output["results"], list)

        for result_dict in json_output["results"]:
            assert "name" in result_dict
            assert "state" in result_dict
            assert "category" in result_dict
            assert "file_path" in result_dict
            assert "module" in result_dict
            assert "assertion_count" in result_dict
            assert "status" in result_dict