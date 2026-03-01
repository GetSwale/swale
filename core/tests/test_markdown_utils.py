#!/usr/bin/env python3
"""Test for markdown utilities."""

import tempfile
from pathlib import Path
from opencode_pipelines.core.utils.markdown_utils import serialize_results_to_markdown_bullets

def test_markdown_serialization():
    """Test markdown serialization functionality."""
    # Create test results as dictionaries (this is what gets passed from evaluate.py)
    test_results = [
        {
            'name': "Drupal\\Tests\\qa_pipe_test\\Unit\\Service\\AdderTest::testAdd",
            'state': "ERROR",
            'category': "Unit",
            'file_path': "Service\\AdderTest",
            'module': "qa_pipe_test",
            'assertion_count': 2,
            'message': "Failed asserting that 3 is equal to 4",
            'line': 42,
            'details': "at /var/www/html/web/modules/custom/qa_pipe_test/src/Service/Adder.php:42",
            'status': "OK"
        }
    ]
    
    # Test markdown generation
    markdown_output = serialize_results_to_markdown_bullets(test_results, 1)
    
    # Verify it contains expected elements
    assert "# Test Results Summary" in markdown_output
    assert "**Exit Code:** 1" in markdown_output
    assert "testAdd" in markdown_output
    assert "Failed asserting that 3 is equal to 4" in markdown_output
    
    print("✓ Markdown serialization test passed")
    
    # Test with empty results
    empty_markdown = serialize_results_to_markdown_bullets([], 0)
    assert "No test results found" in empty_markdown
    print("✓ Empty results test passed")

if __name__ == "__main__":
    test_markdown_serialization()
    print("All tests passed!")