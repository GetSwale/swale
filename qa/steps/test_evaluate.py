#!/usr/bin/env python3
"""Unit tests for the evaluate module."""

import sys
import os
import json
from pathlib import Path
from dataclasses import asdict
import unittest

sys.path.insert(0, str(Path(__file__).parent))

from opencode_pipelines.qa.steps.evaluate import (
    TestResult,
    extract_summary_info,
    parse_failure_entry,
    parse_unit_log,
    parse_kernel_log,
    extract_module_from_test_name,
    extract_filename_from_test_name,
    serialize_results,
    _module_root_from_php
)


class TestExtractSummaryInfo(unittest.TestCase):
    """Test extraction of PHPUnit summary info."""

    def test_valid_summary(self):
        """Test parsing valid PHPUnit summary."""
        log_text = """Tests: 2, Assertions: 4, Errors: 0, Time: 0.1s

There were 2 tests:
1) Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest::testAdd
"""
        tests, assertions, errors = extract_summary_info(log_text)
        self.assertEqual(tests, 2)
        self.assertEqual(assertions, 4)
        self.assertEqual(errors, 0)

    def test_missing_summary(self):
        """Test handling missing summary line."""
        log_text = """Time: 0.1s

There were 2 tests:
"""
        with self.assertRaises(ValueError):
            extract_summary_info(log_text)


class TestParseFailureEntry(unittest.TestCase):
    """Test parsing individual test failure entries."""

    def test_successful_parse(self):
        """Test parsing a failure entry."""
        log_text = """1) Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest::testAdd
Failed asserting that 3 is equal to 4.
at /var/www/html/web/modules/custom/qa_pipe_test/src/Service/Adder.php:42 in Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest->testAdd

"""
        result = parse_failure_entry(log_text, 1, "Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest::testAdd")

        self.assertIsNotNone(result)
        self.assertEqual(result.name, "Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest::testAdd")
        self.assertEqual(result.state, "ERROR")
        self.assertEqual(result.category, "Unit")
        self.assertEqual(result.module, "qa_pipe_test")

    def test_empty_log(self):
        """Test handling empty log."""
        result = parse_failure_entry("", 1, "Test::test")
        self.assertIsNone(result)

    def test_no_match(self):
        """Test when test_name is not found."""
        log_text = """1) SomeTest::testSomething
This is a test log

"""
        result = parse_failure_entry(log_text, 1, "OtherTest::test")
        self.assertIsNone(result)


class TestParseUnitLog(unittest.TestCase):
    """Test parsing unit test logs."""

    def setUp(self):
        """Set up test fixtures."""
        self.sample_log = """Tests: 1, Assertions: 2, Errors: 0, Time: 0.1s

There was 1 error:
1) Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest::testAdd
UnexpectedValueException: Invalid value
at /var/www/html/web/modules/custom/qa_pipe_test/src/Service/Adder.php:42 in AdderTest->testAdd

There were 2 tests:
1) Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest::testAdd
2) SomeOtherTest::testSomething
"""

    def test_valid_log(self):
        """Test parsing valid unit log."""
        log_path = Path("/tmp/phpunit-unit.log")
        log_path.write_text(self.sample_log)

        tests, assertions, errors, results = parse_unit_log(log_path)

        self.assertEqual(tests, 1)
        self.assertEqual(assertions, 2)
        self.assertEqual(errors, 1)
        self.assertEqual(len(results), 1)

        result = results[0]
        self.assertEqual(result.name, "Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest::testAdd")
        self.assertEqual(result.state, "ERROR")
        self.assertEqual(result.category, "Unit")

        log_path.unlink()

    def test_nonexistent_file(self):
        """Test handling nonexistent file."""
        tests, assertions, errors, results = parse_unit_log(Path("/nonexistent/log.log"))
        self.assertEqual(tests, 0)
        self.assertEqual(assertions, 0)
        self.assertEqual(errors, 0)
        self.assertEqual(len(results), 0)


class TestExtractModuleFromTestName(unittest.TestCase):
    """Test extracting module name from test names."""

    def test_valid_module(self):
        """Test extracting valid module name."""
        test_name = "Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest"
        module = extract_module_from_test_name(test_name)
        self.assertEqual(module, "qa_pipe_test")

    def test_no_module(self):
        """Test when no module is found."""
        test_name = "Some\Random\Test"
        module = extract_module_from_test_name(test_name)
        self.assertIsNone(module)

    def test_kernel_test(self):
        """Test extracting module from kernel test."""
        test_name = "Drupal\Tests\qa_pipe_test\Kernel\Service\AdderTest"
        module = extract_module_from_test_name(test_name)
        self.assertEqual(module, "qa_pipe_test")


class TestSerializeResults(unittest.TestCase):
    """Test serializing results to JSON."""

    def test_basic_serialization(self):
        """Test basic serialization with no results."""
        results = []
        exit_code = 0
        json_output = serialize_results(results, exit_code)

        self.assertEqual(json_output["exit_code"], 0)
        self.assertEqual(json_output["test_type"], "Mixed")
        self.assertEqual(json_output["results"], [])
        self.assertIn("timestamp", json_output)

    def test_with_results(self):
        """Test serialization with results."""
        results = [
            TestResult(
                name="Test1",
                state="PASSED",
                category="Unit",
                file_path=None,
                module=None,
                assertion_count=2,
                message=None,
                line=None,
                details=None,
                status="OK"
            )
        ]
        exit_code = 0
        json_output = serialize_results(results, exit_code)

        self.assertEqual(json_output["exit_code"], 0)
        self.assertEqual(len(json_output["results"]), 1)
        self.assertIn("test_type", json_output)

    def test_class_name_extraction(self):
        """Test class name extraction from results."""
        results = [
            TestResult(
                name="Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest::testAdd",
                state="PASSED",
                category="Unit",
                file_path="AdderTest.php",
                module="qa_pipe_test",
                assertion_count=1,
                message=None,
                line=None,
                details=None,
                status="OK"
            )
        ]
        json_output = serialize_results(results, 0)

        self.assertEqual(json_output["class_name"], "Service\\AdderTest")


class TestExtractFilenameFromTestName(unittest.TestCase):
    """Test extracting filename from test names."""

    def test_valid_filename(self):
        """Test extracting valid filename."""
        test_name = "Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest"
        filename = extract_filename_from_test_name(test_name)
        self.assertEqual(filename, "Service\\AdderTest")

    def test_no_filename(self):
        """Test when no filename is found."""
        test_name = "UnknownTest"
        filename = extract_filename_from_test_name(test_name)
        self.assertIsNone(filename)

    def test_kernel_filename(self):
        """Test extracting filename from kernel test."""
        test_name = "Drupal\Tests\qa_pipe_test\Kernel\Service\AdderTest"
        filename = extract_filename_from_test_name(test_name)
        self.assertEqual(filename, "Service\\AdderTest")


class TestModuleRootExtraction(unittest.TestCase):
    """Test extracting module root from PHP file path."""

    def test_absolute_path(self):
        """Test absolute path extraction."""
        project_root = Path("/var/www/html")
        php_file = project_root / "web/modules/custom" / "test_module" / "src" / "Service.php"
        root = _module_root_from_php(php_file, project_root)
        self.assertEqual(root, "web/modules/custom/test_module")

    def test_relative_path(self):
        """Test relative path extraction."""
        project_root = Path("/var/www/html")
        php_file = Path("web/modules/custom/test_module/src/Service.php")
        root = _module_root_from_php(php_file, project_root)
        self.assertEqual(root, "web/modules/custom/test_module")

    def test_no_match(self):
        """Test when path doesn't match pattern."""
        project_root = Path("/var/www/html")
        php_file = project_root / "src" / "Service.php"
        root = _module_root_from_php(php_file, project_root)
        self.assertIsNone(root)


class TestIntegration(unittest.TestCase):
    """Integration tests for the evaluator."""

    def test_full_log_parsing(self):
        """Test full log parsing with various scenarios."""
        log_text = """Tests: 3, Assertions: 5, Errors: 1, Time: 0.5s

There was 1 error:
1) Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest::testAdd
Failed asserting that 3 is equal to 4.
at /var/www/html/web/modules/custom/qa_pipe_test/src/Service/Adder.php:42

There were 2 tests:
1) Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest::testAdd
2) Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest::testSubtract
"""
        log_path = Path("/tmp/full_test.log")
        log_path.write_text(log_text)

        tests, assertions, errors, results = parse_unit_log(log_path)

        self.assertEqual(tests, 3)
        self.assertEqual(assertions, 5)
        self.assertEqual(errors, 1)
        self.assertEqual(len(results), 1)

        result = results[0]
        self.assertEqual(result.name, "Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest::testAdd")
        self.assertEqual(result.state, "ERROR")
        self.assertEqual(result.module, "qa_pipe_test")
        self.assertEqual(result.file_path, "Service\\AdderTest")

        log_path.unlink()

    def test_json_validation(self):
        """Test JSON output validation."""
        results = [
            TestResult(
                name="Test1::testMethod",
                state="PASSED",
                category="Unit",
                file_path="Test1.php",
                module="test_module",
                assertion_count=1,
                message=None,
                line=None,
                details=None,
                status="OK"
            )
        ]

        json_output = serialize_results(results, 0)

        self.assertIsInstance(json_output, dict)
        self.assertIn("exit_code", json_output)
        self.assertIn("class_name", json_output)
        self.assertIn("run_directory", json_output)
        self.assertIn("test_type", json_output)
        self.assertIn("timestamp", json_output)
        self.assertIn("results", json_output)

        self.assertTrue(isinstance(json_output["exit_code"], int))
        self.assertTrue(isinstance(json_output["results"], list))

        for result_dict in json_output["results"]:
            self.assertIn("name", result_dict)
            self.assertIn("state", result_dict)
            self.assertIn("category", result_dict)
            self.assertIn("file_path", result_dict)
            self.assertIn("module", result_dict)
            self.assertIn("assertion_count", result_dict)
            self.assertIn("status", result_dict)


if __name__ == "__main__":
    unittest.main()