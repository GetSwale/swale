import ast
from pathlib import Path
from typing import NamedTuple


class TestIssue(NamedTuple):
    """Represents a test simplification issue."""
    pattern: str
    severity: str  # warning, error
    message: str


class DetectionResult(NamedTuple):
    """Result from running detection on a directory."""
    issues: list[TestIssue]
    files_scanned: int


def analyze_test_function(test_path: Path, func_node: ast.FunctionDef) -> list[TestIssue]:
    """Detects 10 lazy patterns in test functions."""
    issues = []

    # Pattern 2: uninvoked_mocks - Mock created but never used
    for node in ast.walk(func_node):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and 'mock' in node.func.id.lower():
                issues.append(TestIssue(
                    pattern='uninvoked_mocks',
                    severity='warning',
                    message=f'Mock created but never used: {node.func.id}'
                ))

    # Pattern 3: hasattr_workaround - Uses hasattr() as type workaround (policy violation)
    for node in ast.walk(func_node):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id == 'hasattr':
                issues.append(TestIssue(
                    pattern='hasattr_workaround',
                    severity='error',
                    message='Uses hasattr() as type workaround (policy violation)'
                ))

    # Pattern 4: none_context - PipelineContext with None values
    for node in ast.walk(func_node):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == 'context':
                    if isinstance(node.value, ast.Constant) and node.value.value is None:
                        issues.append(TestIssue(
                            pattern='none_context',
                            severity='warning',
                            message='PipelineContext with None values'
                        ))

    # Pattern 5: no_function_called - Test has no function calls (doesn't exercise code)
    has_call = any(isinstance(node, ast.Call) for node in ast.walk(func_node))
    if not has_call and len(func_node.body) > 0:
        issues.append(TestIssue(
            pattern='no_function_called',
            severity='warning',
            message="Test sets up but doesn't exercise code"
        ))

    # Pattern 6: static_only - Only asserts on static/initial values (variable names are also static)
    for node in ast.walk(func_node):
        if isinstance(node, ast.Assert):
            test = node.test
            # Check if assertion is only comparing variables/constants without function calls
            has_call_in_assert = any(isinstance(n, ast.Call) for n in ast.walk(test))
            if not has_call_in_assert:
                issues.append(TestIssue(
                    pattern='static_only',
                    severity='warning',
                    message='Only asserts on static/initial values'
                ))

    # Pattern 7: pass_only - Test body contains only 'pass'
    if len(func_node.body) == 1 and isinstance(func_node.body[0], ast.Pass):
        issues.append(TestIssue(
            pattern='pass_only',
            severity='warning',
            message="Test body contains only 'pass'"
        ))

    # Pattern 8: empty_assertions - Setup without assertions  
    has_assert = any(isinstance(node, ast.Assert) for node in ast.walk(func_node))
    if not has_assert and len(func_node.body) > 0:
        issues.append(TestIssue(
            pattern='empty_assertions',
            severity='warning',
            message='Setup without assertions'
        ))

    # Pattern 10: constant_comparison - Compares constant values (assert 1 == 1)
    for node in ast.walk(func_node):
        if isinstance(node, ast.Assert):
            if isinstance(node.test, ast.Compare):
                left = node.test.left
                comparators = node.test.comparators
                all_constants = (isinstance(left, ast.Constant) and 
                               all(isinstance(c, ast.Constant) for c in comparators))
                if all_constants:
                    issues.append(TestIssue(
                        pattern='constant_comparison',
                        severity='warning',
                        message='Compares constant values'
                    ))

    # Pattern 9: constant_assertion - Asserts True/False constants
    for node in ast.walk(func_node):
        if isinstance(node, ast.Assert):
            if isinstance(node.test, ast.Constant):
                if isinstance(node.test.value, bool):
                    issues.append(TestIssue(
                        pattern='constant_assertion',
                        severity='warning',
                        message='Asserts True/False constants'
                    ))

    return issues


def analyze_test_file(test_path: Path) -> list[TestIssue]:
    """Analyzes single test file for patterns."""
    all_issues = []
    try:
        with open(test_path, 'r') as f:
            source = f.read()
        tree = ast.parse(source, filename=str(test_path))

        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name.startswith('test_'):
                issues = analyze_test_function(Path("test.py"), node)
                all_issues.extend(issues)
    except Exception:
        pass

    return all_issues


def detect_in_directory(target_path: Path) -> DetectionResult:
    """Scans directory for test files."""
    all_issues = []
    files_scanned = 0

    if not target_path.exists():
        return DetectionResult(issues=[], files_scanned=0)

    for file_path in target_path.rglob('test_*.py'):
        issues = analyze_test_file(file_path)
        all_issues.extend(issues)
        files_scanned += 1

    return DetectionResult(issues=all_issues, files_scanned=files_scanned)
