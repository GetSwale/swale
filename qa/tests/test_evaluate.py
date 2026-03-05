#!/usr/bin/env python3
"""Unit tests for the evaluate module."""

import json
from pathlib import Path

from opencode_pipelines.qa.steps.evaluate import (
    ResultRecord,
    _module_root_from_php,
    extract_filename_from_test_name,
    extract_module_from_test_name,
    parse_json_result,
    parse_kernel_log,
    parse_unit_log,
    serialize_results,
)


class TestParseJsonResult:
    """Test parsing PHPUnit JSON results."""

    def test_parse_failure(self) -> None:
        """Test parsing a failed test from JSON."""
        json_data = {
            "counts": {
                "tests": 1,
                "failed": 1,
                "assertions": 2,
                "errors": 0,
                "warnings": 0,
                "deprecations": 0,
                "notices": 0,
                "success": 0,
                "incomplete": 0,
                "risky": 0,
                "skipped": 0,
            },
            "failed": [
                {
                    "test_class": "Drupal\\Tests\\qa_pipe_test\\Unit\\Service\\AdderTest",
                    "test_method": "testAdd",
                    "message": "Failed asserting that 3 is equal to 4.",
                    "exception_class": "PHPUnit\\Framework\\ExpectationFailedException",
                    "line": 42,
                }
            ],
        }

        tests, assertions, errors, results = parse_json_result(json_data, "Unit")

        assert tests == 1
        assert assertions == 2
        assert errors == 1
        assert len(results) == 1

        result = results[0]
        assert (
            result.name == r"Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest::testAdd"
        )
        assert result.state == "ERROR"
        assert result.category == "Unit"
        assert result.line == 42
        assert result.message == "Failed asserting that 3 is equal to 4."

    def test_parse_multiple_failures(self) -> None:
        """Test parsing multiple failed tests."""
        json_data = {
            "counts": {
                "tests": 2,
                "failed": 2,
                "assertions": 5,
                "errors": 1,
                "success": 0,
            },
            "failed": [
                {
                    "test_class": "Drupal\\Tests\\qa_pipe_test\\Unit\\Service\\AdderTest",
                    "test_method": "testAdd",
                    "message": "Failed asserting that 3 is equal to 4.",
                    "line": 42,
                },
                {
                    "test_class": "Drupal\\Tests\\qa_pipe_test\\Unit\\Service\\AdderTest",
                    "test_method": "testSubtract",
                    "message": "Failed asserting that -1 is equal to 0.",
                    "line": 56,
                },
            ],
        }

        _tests, _assertions, _errors, results = parse_json_result(json_data, "Unit")

        assert len(results) == 2
        assert all(r.category == "Unit" for r in results)

    def test_parse_success(self) -> None:
        """Test parsing successful tests (no failures)."""
        json_data = {
            "counts": {
                "tests": 3,
                "failed": 0,
                "assertions": 6,
                "errors": 0,
                "success": 3,
            },
            "failed": [],
        }

        tests, assertions, errors, results = parse_json_result(json_data, "Unit")

        assert tests == 3
        assert assertions == 6
        assert errors == 0
        assert len(results) == 0

    def test_parse_new_format_with_line_number(self) -> None:
        """Test parsing new JSON format with line_number field."""
        json_data = {
            "counts": {
                "tests": 1,
                "failed": 1,
                "assertions": 2,
                "errors": 0,
                "success": 0,
            },
            "failed": [
                {
                    "class_name": "Drupal\\Tests\\qa_pipe_test\\Unit\\Service\\AdderTest",
                    "method_name": "testAdd",
                    "line_number": 42,
                    "failure_reason": "Failed asserting that 3 is equal to 4.",
                }
            ],
        }

        tests, _assertions, _errors, results = parse_json_result(json_data, "Unit")

        assert tests == 1
        assert len(results) == 1
        result = results[0]
        assert result.line == 42
        assert result.message == "Failed asserting that 3 is equal to 4."

    def test_parse_mixed_field_names(self) -> None:
        """Test parsing JSON with mixed field names (backward compatibility)."""
        json_data = {
            "counts": {"tests": 2, "failed": 1, "assertions": 3},
            "failed": [
                {
                    "class_name": "Drupal\\Tests\\qa_pipe_test\\Unit\\Service\\AdderTest",
                    "method_name": "testAdd",
                    "line_number": 42,
                    "failure_reason": "Error message",
                },
                {
                    "test_class": "Drupal\\Tests\\qa_pipe_test\\Unit\\Service\\SubtractorTest",
                    "test_method": "testSubtract",
                    "message": "Another error",
                    "line": 56,
                },
            ],
        }

        _tests, _assertions, _errors, results = parse_json_result(json_data, "Unit")

        assert len(results) == 2
        # First result uses new format fields
        assert results[0].line == 42
        assert results[0].message == "Error message"
        # Second result uses legacy format fields
        assert results[1].line == 56
        assert results[1].message == "Another error"

    def test_parse_errors_array(self) -> None:
        """Test parsing errors array from new format."""
        json_data = {
            "counts": {"tests": 2, "errored": 1, "failed": 0, "assertions": 3},
            "errors": [
                {
                    "class_name": "Drupal\\Tests\\qa_pipe_test\\Unit\\Service\\AdderTest",
                    "method_name": "testAdd",
                    "line_number": 42,
                    "failure_reason": "Fatal error occurred",
                }
            ],
        }

        tests, _assertions, errors_count, results = parse_json_result(json_data, "Unit")

        assert tests == 2
        assert errors_count == 1
        assert len(results) == 1
        assert results[0].state == "ERROR"

    def test_parse_skipped_tests(self) -> None:
        """Test parsing skipped tests."""
        json_data = {
            "counts": {"tests": 3, "skipped": 2, "failed": 0, "assertions": 1},
            "skipped": [
                {
                    "class_name": "Drupal\\Tests\\qa_pipe_test\\Unit\\Service\\AdderTest",
                    "method_name": "testSkip",
                    "line_number": 30,
                    "failure_reason": "Skipped: requires external service",
                }
            ],
        }

        tests, _assertions, _errors_count, results = parse_json_result(
            json_data, "Unit"
        )

        assert tests == 3
        assert len(results) == 1
        assert results[0].state == "SKIPPED"
        assert results[0].line == 30

    def test_parse_legacy_summary_format(self) -> None:
        """Test parsing legacy summary format for backward compatibility."""
        json_data = {
            "summary": {
                "tests": 2,
                "failed": 1,
                "assertions": 4,
                "errors": 0,
                "success": 1,
            },
            "tests": [
                {
                    "test_class": "Drupal\\Tests\\qa_pipe_test\\Unit\\Service\\AdderTest",
                    "test_method": "testAdd",
                    "message": "Legacy format error",
                    "line": 42,
                }
            ],
        }

        tests, _assertions, _errors_count, results = parse_json_result(
            json_data, "Unit"
        )

        assert tests == 2
        assert len(results) == 1
        assert results[0].message == "Legacy format error"


class TestParseUnitLog:
    """Test parsing unit test logs."""

    def test_valid_log(self, tmp_path: Path) -> None:
        """Test parsing valid unit log JSON."""
        json_data = {
            "counts": {
                "tests": 1,
                "failed": 1,
                "assertions": 2,
                "errors": 0,
                "success": 0,
            },
            "failed": [
                {
                    "test_class": "Drupal\\Tests\\qa_pipe_test\\Unit\\Service\\AdderTest",
                    "test_method": "testAdd",
                    "message": "Invalid value",
                    "exception_class": "UnexpectedValueException",
                    "line": 42,
                }
            ],
        }

        log_path = tmp_path / "phpunit-results.json"
        log_path.write_text(json.dumps(json_data), encoding="utf-8")

        tests, assertions, errors, results = parse_unit_log(log_path)

        assert tests == 1
        assert assertions == 2
        assert errors == 1
        assert len(results) == 1

    def test_nonexistent_file(self) -> None:
        """Test handling nonexistent file."""
        tests, assertions, errors, results = parse_unit_log(
            Path("/nonexistent/log.json")
        )
        assert tests == 0
        assert assertions == 0
        assert errors == 0
        assert len(results) == 0

    def test_invalid_json(self, tmp_path: Path) -> None:
        """Test handling invalid JSON."""
        log_path = tmp_path / "invalid.json"
        log_path.write_text("not valid json", encoding="utf-8")

        tests, assertions, errors, results = parse_unit_log(log_path)
        assert tests == 0
        assert assertions == 0
        assert errors == 0
        assert len(results) == 0


class TestParseKernelLog:
    """Test parsing kernel test logs."""

    def test_valid_log(self, tmp_path: Path) -> None:
        """Test parsing valid kernel log JSON."""
        json_data = {
            "counts": {
                "tests": 1,
                "failed": 1,
                "assertions": 2,
                "errors": 0,
                "success": 0,
            },
            "failed": [
                {
                    "test_class": "Drupal\\Tests\\qa_pipe_test\\Kernel\\Service\\AdderTest",
                    "test_method": "testAdd",
                    "message": "Invalid value",
                    "exception_class": "UnexpectedValueException",
                    "line": 42,
                }
            ],
        }

        log_path = tmp_path / "phpunit-kernel-results.json"
        log_path.write_text(json.dumps(json_data), encoding="utf-8")

        tests, assertions, errors, results = parse_kernel_log(log_path)

        assert tests == 1
        assert assertions == 2
        assert errors == 1
        assert len(results) == 1

    def test_nonexistent_file(self) -> None:
        """Test handling nonexistent file."""
        tests, assertions, errors, results = parse_kernel_log(
            Path("/nonexistent/log.json")
        )
        assert tests == 0
        assert assertions == 0
        assert errors == 0
        assert len(results) == 0


class TestExtractModuleFromTestName:
    """Test extracting module name from test names."""

    def test_valid_module(self) -> None:
        """Test extracting valid module name."""
        test_name = r"Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest"
        module = extract_module_from_test_name(test_name)
        assert module == "qa_pipe_test"

    def test_no_module(self) -> None:
        """Test when no module is found."""
        test_name = "Some\\Random\\Test"
        module = extract_module_from_test_name(test_name)
        assert module is None

    def test_kernel_test(self) -> None:
        """Test extracting module from kernel test."""
        test_name = r"Drupal\Tests\qa_pipe_test\Kernel\Service\AdderTest"
        module = extract_module_from_test_name(test_name)
        assert module == "qa_pipe_test"


class TestExtractFilenameFromTestName:
    """Test extracting filename from test names."""

    def test_valid_filename(self) -> None:
        """Test extracting valid filename."""
        test_name = r"Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest"
        filename = extract_filename_from_test_name(test_name)
        assert filename == r"Service\AdderTest"

    def test_no_filename(self) -> None:
        """Test when no filename is found."""
        test_name = r"UnknownTest"
        filename = extract_filename_from_test_name(test_name)
        assert filename is None

    def test_kernel_filename(self) -> None:
        """Test extracting filename from kernel test."""
        test_name = r"Drupal\Tests\qa_pipe_test\Kernel\Service\AdderTest"
        filename = extract_filename_from_test_name(test_name)
        assert filename == r"Service\AdderTest"


class TestSerializeResults:
    """Test serializing results to JSON."""

    def test_basic_serialization(self) -> None:
        """Test basic serialization with no results."""
        from opencode_pipelines.qa.steps.evaluate import ResultRecord

        results: list[ResultRecord] = []
        exit_code = 0
        json_output = serialize_results(results, exit_code)

        assert json_output["exit_code"] == 0
        assert json_output["test_type"] == "Mixed"
        assert json_output["results"] == []
        assert "timestamp" in json_output

    def test_with_results(self) -> None:
        """Test serialization with results."""
        result_records: list[ResultRecord] = [
            ResultRecord(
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
        json_output = serialize_results(result_records, exit_code)

        assert json_output["exit_code"] == 0
        assert len(json_output["results"]) == 1
        assert "test_type" in json_output

    def test_class_name_extraction(self) -> None:
        """Test class name extraction from results."""
        results = [
            ResultRecord(
                name=r"Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest::testAdd",
                state="PASSED",
                category="Unit",
                file_path=None,
                module=None,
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

    def test_absolute_path(self) -> None:
        """Test absolute path extraction."""
        project_root = Path("/var/www/html")
        php_file = (
            project_root / "web/modules/custom" / "test_module" / "src" / "Service.php"
        )
        root = _module_root_from_php(php_file, project_root)
        assert root == "web/modules/custom/test_module"

    def test_relative_path(self) -> None:
        """Test relative path extraction."""
        project_root = Path("/var/www/html")
        php_file = Path("web/modules/custom/test_module/src/Service.php")
        root = _module_root_from_php(php_file, project_root)
        assert root == "web/modules/custom/test_module"

    def test_no_match(self) -> None:
        """Test when path doesn't match pattern."""
        project_root = Path("/var/www/html")
        php_file = project_root / "src" / "Service.php"
        root = _module_root_from_php(php_file, project_root)
        assert root is None


class TestIntegration:
    """Integration tests for the evaluator."""

    def test_full_json_parsing(self, tmp_path: Path) -> None:
        """Test full JSON parsing with various scenarios."""
        json_data = {
            "counts": {
                "tests": 3,
                "failed": 1,
                "assertions": 5,
                "errors": 0,
                "warnings": 0,
                "deprecations": 0,
                "notices": 0,
                "success": 2,
                "incomplete": 0,
                "risky": 0,
                "skipped": 0,
            },
            "failed": [
                {
                    "test_class": "Drupal\\Tests\\qa_pipe_test\\Unit\\Service\\AdderTest",
                    "test_method": "testAdd",
                    "message": "Failed asserting that 3 is equal to 4.",
                    "exception_class": "PHPUnit\\Framework\\ExpectationFailedException",
                    "line": 42,
                }
            ],
        }

        log_path = tmp_path / "phpunit-results.json"
        log_path.write_text(json.dumps(json_data), encoding="utf-8")

        tests, assertions, errors, results = parse_unit_log(log_path)

        assert tests == 3
        assert assertions == 5
        assert errors == 1
        assert len(results) == 1

        result = results[0]
        assert (
            result.name == r"Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest::testAdd"
        )
        assert result.state == "ERROR"
        assert result.module == "qa_pipe_test"

    def test_json_validation(self) -> None:
        """Test JSON output validation."""
        results = [
            ResultRecord(
                name="Test1::testMethod",
                state="PASSED",
                category="Unit",
                file_path=None,
                module=None,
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
