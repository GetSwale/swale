#!/usr/bin/env python3
"""
Test file for validating gate() function behavior and identifying gaps in test coverage.
This file should be placed in src/opencode_pipelines/core/tests/test_gate_function.py
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from opencode_pipelines.core.blueprint import gate

def test_gate_function_integer_handling():
    """Test that gate() function properly handles integer start_at values."""
    step_slugs = ['preflight', 'analyze', 'plan', 'review', 'implement', 'run_tests', 'validate']
    
    # Test case 1: start_at = 0 should allow all steps (indices 0-6 >= 0)
    assert gate(0, 'preflight', step_slugs) == True, "Step at index 0 should run when start_at=0"
    assert gate(0, 'analyze', step_slugs) == True, "Step at index 1 should run when start_at=0"
    assert gate(0, 'validate', step_slugs) == True, "Step at index 6 should run when start_at=0"
    
    # Test case 2: start_at = 1 should allow steps from index 1 onward
    assert gate(1, 'preflight', step_slugs) == False, "Step at index 0 should NOT run when start_at=1"
    assert gate(1, 'analyze', step_slugs) == True, "Step at index 1 should run when start_at=1"
    assert gate(1, 'validate', step_slugs) == True, "Step at index 6 should run when start_at=1"
    
    # Test case 3: start_at = 3 should allow steps from index 3 onward
    assert gate(3, 'preflight', step_slugs) == False, "Step at index 0 should NOT run when start_at=3"
    assert gate(3, 'analyze', step_slugs) == False, "Step at index 1 should NOT run when start_at=3"
    assert gate(3, 'plan', step_slugs) == False, "Step at index 2 should NOT run when start_at=3"
    assert gate(3, 'review', step_slugs) == True, "Step at index 3 should run when start_at=3"
    assert gate(3, 'validate', step_slugs) == True, "Step at index 6 should run when start_at=3"
    
    # Test case 4: start_at = -1 (negative) should allow all steps
    assert gate(-1, 'preflight', step_slugs) == True, "Negative start_at should allow all steps"
    assert gate(-1, 'validate', step_slugs) == True, "Negative start_at should allow all steps"
    
    # Test case 5: start_at = 7 (out of bounds index > max index 6) returns False for all steps
    assert gate(7, 'preflight', step_slugs) == False, "Out of bounds integer goes to index comparison"
    assert gate(7, 'validate', step_slugs) == False, "Out of bounds integer goes to index comparison"
    
    print("All gate() function tests passed!")

def test_gate_function_string_handling():
    """Test that gate() function properly handles string start_at values."""
    step_slugs = ['preflight', 'analyze', 'plan', 'review', 'implement', 'run_tests', 'validate']
    
    # Test case: string start_at that exists
    assert gate('analyze', 'preflight', step_slugs) == False, "Step before start_at should not run"
    assert gate('analyze', 'analyze', step_slugs) == True, "Step at start_at should run"
    assert gate('analyze', 'validate', step_slugs) == True, "Step after start_at should run"
    
    # Test case: string start_at that doesn't exist returns False (intentional - don't run if slug not found)
    assert gate('ghost', 'preflight', step_slugs) == False, "Non-existent string slug should return False"
    assert gate('ghost', 'validate', step_slugs) == False, "Non-existent string slug should return False"
    
    print("All gate() string handling tests passed!")

def test_gate_function_none_handling():
    """Test that gate() function properly handles None start_at values."""
    step_slugs = ['preflight', 'analyze', 'plan', 'review', 'implement', 'run_tests', 'validate']
    
    assert gate(None, 'preflight', step_slugs) == True, "None start_at should allow all steps"
    assert gate(None, 'validate', step_slugs) == True, "None start_at should allow all steps"
    
    print("All gate() None handling tests passed!")

if __name__ == "__main__":
    test_gate_function_integer_handling()
    test_gate_function_string_handling()
    test_gate_function_none_handling()
    print("All tests passed successfully!")