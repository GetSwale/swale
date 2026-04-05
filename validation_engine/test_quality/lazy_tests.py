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


def has_real_setup(node: ast.FunctionDef) -> bool:
    """Check if test body contains actual code execution (not just assignments)."""
    for stmt in node.body:
        # Check for function/method calls, object creation with __init__, etc.
        for child in ast.walk(stmt):
            if isinstance(child, ast.Call):
                return True
    return False


def analyze_test_function(
    test_path: Path, func_node: ast.FunctionDef
) -> list[TestIssue]:
    """Detects lazy test patterns with improved accuracy."""
    issues = []

    # Count different types of calls in the test body
    all_calls = [node for node in ast.walk(func_node) if isinstance(node, ast.Call)]

    # Separate setup calls from assertion-related calls
    setup_calls = []
    assert_calls = []

    for call in all_calls:
        # Find which statement contains this call
        for stmt in func_node.body:
            for child in ast.walk(stmt):
                if child is call:
                    if isinstance(stmt, (ast.Assert, ast.Expr)):
                        assert_calls.append(call)
                    else:
                        setup_calls.append(call)
                    break

    # Pattern 1: pass_only - Test body contains only 'pass'
    if len(func_node.body) == 1 and isinstance(func_node.body[0], ast.Pass):
        issues.append(
            TestIssue(
                pattern="pass_only",
                severity="warning",
                message="Test body contains only 'pass'",
            )
        )

    # Pattern 2: no_function_called - No actual code execution
    # More accurate: check if there are ANY calls (including constructors)
    if len(all_calls) == 0 and len(func_node.body) > 0:
        issues.append(
            TestIssue(
                pattern="no_function_called",
                severity="warning",
                message="Test sets up but doesn't exercise any code",
            )
        )

    # Pattern 3: uninvoked_mocks - Mock created but never actually used (called as method or passed to function)

    # First, build a mapping of variable names that hold mocks
    mock_var_names = {}  # Maps variable name -> whether it's a mock
    for call in all_calls:
        if isinstance(call.func, ast.Name):
            func_id = call.func.id.lower()
            is_mock_call = any(mock_kw in func_id for mock_kw in ["mock", "patch"])

            if is_mock_call:
                # Find what variable this MagicMock is assigned to
                for node_in_test in ast.walk(func_node):
                    if isinstance(node_in_test, ast.Assign):
                        for target in node_in_test.targets:
                            if isinstance(target, ast.Name):
                                mock_var_names[target.id] = True

    # Now check if each mock-holding variable is used
    for var_name, is_mock in mock_var_names.items():
        mock_used = False

        # Check various ways a mock can be used:
        for node_in_test in ast.walk(func_node):
            # Used as argument to function call
            if isinstance(node_in_test, ast.Call):
                for arg in node_in_test.args:
                    if isinstance(arg, ast.Name) and arg.id == var_name:
                        mock_used = True
                        break
                if mock_used:
                    break

            # Method called on the mock (e.g., mock.method())
            if isinstance(node_in_test, ast.Attribute):
                if (
                    isinstance(node_in_test.value, ast.Name)
                    and node_in_test.value.id == var_name
                ):
                    mock_used = True
                    break

            # Assigned to an attribute (e.g., ctx.runner = runner uses the 'runner' variable)
            if isinstance(node_in_test, ast.Assign):
                if (
                    isinstance(node_in_test.value, ast.Name)
                    and node_in_test.value.id == var_name
                ):
                    mock_used = True
                    break

        if not mock_used:
            issues.append(
                TestIssue(
                    pattern="uninvoked_mocks",
                    severity="warning",
                    message=f"Mock created but never used: {var_name}",
                )
            )

    # Pattern 4: hasattr_workaround - Uses hasattr() as type workaround (policy violation)
    for node in ast.walk(func_node):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id == "hasattr":
                issues.append(
                    TestIssue(
                        pattern="hasattr_workaround",
                        severity="error",
                        message="Uses hasattr() as type workaround (policy violation)",
                    )
                )

    # Pattern 5: none_context - PipelineContext with None values
    for node in ast.walk(func_node):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "context":
                    if (
                        isinstance(node.value, ast.Constant)
                        and node.value.value is None
                    ):
                        issues.append(
                            TestIssue(
                                pattern="none_context",
                                severity="warning",
                                message="PipelineContext with None values",
                            )
                        )

    # Pattern 6: static_only - IMPROVED VERSION
    # Only flag if: has setup calls BUT all assertions check initial/default state without verifying behavior
    has_setup = len(setup_calls) > 0
    has_assertions = any(isinstance(node, ast.Assert) for node in ast.walk(func_node))

    if has_setup and has_assertions:
        # Check if there are method calls (not just constructors) that could indicate behavior testing
        has_method_calls = False
        for call in all_calls:
            if isinstance(call.func, ast.Attribute):  # Method call like obj.method()
                has_method_calls = True
                break

        # Only flag as static_only if there are NO method calls being tested
        # (i.e., all calls are just object creation/initialization)
        if not has_method_calls:
            issues.append(
                TestIssue(
                    pattern="static_only",
                    severity="warning",
                    message="Only asserts on initial state without testing behavior",
                )
            )

    # Pattern 7: empty_assertions - Setup with no assertions
    has_assert = any(isinstance(node, ast.Assert) for node in ast.walk(func_node))
    if not has_assert and len(func_node.body) > 0:
        issues.append(
            TestIssue(
                pattern="empty_assertions",
                severity="warning",
                message="Setup without assertions",
            )
        )

    # Pattern 8: constant_comparison - Compares constant values (assert 1 == 1)
    for node in ast.walk(func_node):
        if isinstance(node, ast.Assert):
            if isinstance(node.test, ast.Compare):
                left = node.test.left
                comparators = node.test.comparators
                all_constants = isinstance(left, ast.Constant) and all(
                    isinstance(c, ast.Constant) for c in comparators
                )
                if all_constants:
                    issues.append(
                        TestIssue(
                            pattern="constant_comparison",
                            severity="warning",
                            message="Compares constant values",
                        )
                    )

    # Pattern 9: constant_assertion - Asserts True/False constants
    for node in ast.walk(func_node):
        if isinstance(node, ast.Assert):
            if isinstance(node.test, ast.Constant):
                if isinstance(node.test.value, bool):
                    issues.append(
                        TestIssue(
                            pattern="constant_assertion",
                            severity="warning",
                            message="Asserts True/False constants",
                        )
                    )

    return issues


def analyze_test_file(test_path: Path) -> list[TestIssue]:
    """Analyzes single test file for patterns."""
    all_issues = []
    try:
        with open(test_path) as f:
            source = f.read()
        tree = ast.parse(source, filename=str(test_path))

        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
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

    for file_path in target_path.rglob("test_*.py"):
        issues = analyze_test_file(file_path)
        all_issues.extend(issues)
        files_scanned += 1

    return DetectionResult(issues=all_issues, files_scanned=files_scanned)
