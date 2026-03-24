import ast
from pathlib import Path
import pytest
from opencode_pipelines.validation_engine.test_quality.lazy_tests import TestIssue, DetectionResult, analyze_test_function, detect_in_directory


def test_detects_hasattr_workaround():
    """Test detection of hasattr workaround pattern."""
    code = """
def test_something():
    if hasattr(obj, 'attr'):
        pass
"""
    tree = ast.parse(code)
    func_node = tree.body[0]
    issues = analyze_test_function(Path("test.py"), func_node)

    assert any(issue.pattern == 'hasattr_workaround' for issue in issues)
    assert any(issue.severity == 'error' for issue in issues)


def test_detects_uninvoked_mocks():
    """Test detection of uninvoked mocks."""
    # Mock created but never used, and there's a function call elsewhere
    code = """
def test_example():
    mock = MagicMock()
    some_function()  # Function called but mock not used
"""
    tree = ast.parse(code)
    func_node = tree.body[0]
    issues = analyze_test_function(Path("test.py"), func_node)

    assert any(issue.pattern == 'uninvoked_mocks' for issue in issues)


def test_detects_pass_only():
    """Test detection of pass-only test body."""
    code = """
def test_example():
    pass
"""
    tree = ast.parse(code)
    func_node = tree.body[0]
    issues = analyze_test_function(Path("test.py"), func_node)

    assert any(issue.pattern == 'pass_only' for issue in issues)


def test_detects_constant_assertion():
    """Test detection of constant assertions."""
    code = """
def test_example():
    assert True
"""
    tree = ast.parse(code)
    func_node = tree.body[0]
    issues = analyze_test_function(Path("test.py"), func_node)

    assert any(issue.pattern == 'constant_assertion' for issue in issues)


def test_detects_constant_comparison():
    """Test detection of constant comparisons."""
    code = """
def test_example():
    assert 1 == 1
"""
    tree = ast.parse(code)
    func_node = tree.body[0]
    issues = analyze_test_function(Path("test.py"), func_node)

    assert any(issue.pattern == 'constant_comparison' for issue in issues)


def test_detects_empty_assertions():
    """Test detection of setup without assertions."""
    code = """
def test_example():
    context = PipelineContext()
    context.value = 42
"""
    tree = ast.parse(code)
    func_node = tree.body[0]
    issues = analyze_test_function(Path("test.py"), func_node)

    assert any(issue.pattern == 'empty_assertions' for issue in issues)


def test_detects_no_function_called():
    """Test detection of setup without function calls."""
    code = """
def test_example():
    value = 42
"""
    tree = ast.parse(code)
    func_node = tree.body[0]
    issues = analyze_test_function(Path("test.py"), func_node)

    assert any(issue.pattern == 'no_function_called' for issue in issues)


def test_detects_none_context():
    """Test detection of None context."""
    code = """
def test_example():
    context = None
"""
    tree = ast.parse(code)
    func_node = tree.body[0]
    issues = analyze_test_function(Path("test.py"), func_node)

    assert any(issue.pattern == 'none_context' for issue in issues)


def test_detects_static_only():
    """Test detection of static-only assertions."""
    # Object created (setup call) but assertion only checks initial state, not behavior
    code = """
def test_example():
    obj1 = MyClass()  # Constructor call - setup
    obj2 = OtherClass()  # Another constructor
    assert obj1.value == 42  # Only checking initial/default values, no methods called
"""
    tree = ast.parse(code)
    func_node = tree.body[0]
    issues = analyze_test_function(Path("test.py"), func_node)

    assert any(issue.pattern == 'static_only' for issue in issues)


def test_detect_in_directory():
    """Test directory scanning functionality."""
    import shutil
    
    tmp_path = Path("/tmp/test_scan_67890")
    if tmp_path.exists():
        shutil.rmtree(tmp_path)
    
    tmp_path.mkdir(exist_ok=True)

    (tmp_path / "test_one.py").write_text("def test_a(): pass")
    (tmp_path / "test_two.py").write_text("def test_b(): assert True")

    result = detect_in_directory(tmp_path)

    assert result.files_scanned == 2
    assert len(result.issues) > 0

    shutil.rmtree(tmp_path, ignore_errors=True)
