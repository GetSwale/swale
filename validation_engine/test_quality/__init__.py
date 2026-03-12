"""Test quality validation - Detect anti-patterns in test code.

This module provides functions for analyzing test files and detecting
common lazy testing patterns via AST analysis:
- metadata_only: Checks metadata without function calls
- uninvoked_mocks: Mock created but never used  
- hasattr_workaround: Uses hasattr() as type workaround (policy violation)
- none_context: PipelineContext with None values
- no_function_called: Test sets up but doesn't exercise code
- static_only: Only asserts on static/initial values
- pass_only: Test body contains only 'pass'
- empty_assertions: Setup without assertions
- constant_assertion: Asserts True/False constants
- constant_comparison: Compares constant values (assert 1 == 1)

Usage:
    from opencode_pipelines.validation_engine.test_quality.lazy_tests import detect_in_directory
    result = detect_in_directory(Path("src/opencode_pipelines"))
"""

from .lazy_tests import detect_in_directory
from .imports import validate_test_file

__all__ = ["detect_in_directory", "validate_test_file"]