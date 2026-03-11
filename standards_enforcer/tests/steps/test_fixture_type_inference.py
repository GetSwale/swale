"""Tests for FixtureFixer with full type annotations."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import io
import libcst as cst
import pytest

from opencode_pipelines.standards_enforcer.steps.fixture_type_inference import (
    FixtureFixer,
    FixtureTypeInferenceResult,
    parse_type_annotation,
)


def test_fixture_type_inference_result_success() -> None:
    """Test FixtureTypeInferenceResult with successful inference."""
    result = FixtureTypeInferenceResult(
        success=True,
        inferred_type="str",
        reason=None,
    )

    assert result.success is True
    assert result.inferred_type == "str"
    assert result.reason is None


def test_fixture_type_inference_result_failure() -> None:
    """Test FixtureTypeInferenceResult with failed inference."""
    result = FixtureTypeInferenceResult(
        success=False,
        inferred_type=None,
        reason="No return statement",
    )

    assert result.success is False
    assert result.inferred_type is None
    assert result.reason == "No return statement"


def test_fixture_type_inference_result_all_fields() -> None:
    """Test FixtureTypeInferenceResult with all fields populated."""
    result = FixtureTypeInferenceResult(
        success=True,
        inferred_type="int",
        reason=None,
    )

    assert result.success is True
    assert result.inferred_type == "int"


def test_fixture_type_inference_result_default_reason() -> None:
    """Test FixtureTypeInferenceResult with default reason field."""
    result = FixtureTypeInferenceResult(success=True)

    assert result.reason is None




def test_fix_fixture_with_simple_string_return(tmp_path: Path) -> None:
    """Test fix_fixture with a fixture returning a string."""
    content = """import pytest


@pytest.fixture
def name():
    return 'test'

"""
    test_file = tmp_path / "test_simple.py"
    test_file.write_text(content)
    fixer = FixtureFixer()
    result = fixer.fix_fixture(test_file)

    assert result is True
    assert "def name() -> str:" in test_file.read_text()




def test_fix_fixture_with_int_return(tmp_path: Path) -> None:
    """Test fix_fixture with a fixture returning an int."""
    content = """import pytest


@pytest.fixture
def count():
    return 42

"""
    test_file = tmp_path / "test_int.py"
    test_file.write_text(content)
    fixer = FixtureFixer()
    result = fixer.fix_fixture(test_file)

    assert result is True
    assert "def count() -> int:" in test_file.read_text()




def test_fix_fixture_with_list_return(tmp_path: Path) -> None:
    """Test fix_fixture with a fixture returning an empty list."""
    content = """import pytest


@pytest.fixture
def items():
    return []

"""
    test_file = tmp_path / "test_list.py"
    test_file.write_text(content)
    fixer = FixtureFixer()
    result = fixer.fix_fixture(test_file)

    assert result is True
    assert "def items() -> list[Any]:" in test_file.read_text()




def test_fix_fixture_with_dict_return(tmp_path: Path) -> None:
    """Test fix_fixture with a fixture returning an empty dict."""
    content = """import pytest


@pytest.fixture
def config():
    return {}

"""
    test_file = tmp_path / "test_dict.py"
    test_file.write_text(content)
    fixer = FixtureFixer()
    result = fixer.fix_fixture(test_file)

    assert result is True
    assert "def config() -> dict[str, Any]:" in test_file.read_text()




def test_fix_fixture_with_no_return(tmp_path: Path) -> None:
    """Test fix_fixture with a fixture that has no return statement."""
    content = """import pytest


@pytest.fixture
def setup():
    pass

"""
    test_file = tmp_path / "test_no_return.py"
    test_file.write_text(content)
    fixer = FixtureFixer()
    result = fixer.fix_fixture(test_file)

    assert result is False




def test_fix_fixture_with_none_return(tmp_path: Path) -> None:
    """Test fix_fixture with a fixture returning None."""
    content = """import pytest


@pytest.fixture
def teardown():
    return None

"""
    test_file = tmp_path / "test_none.py"
    test_file.write_text(content)
    fixer = FixtureFixer()
    result = fixer.fix_fixture(test_file)

    assert result is True
    assert "def teardown() -> None:" in test_file.read_text()




def test_fix_fixture_with_multiple_fixtures(tmp_path: Path) -> None:
    """Test fix_fixture with multiple fixtures in one file."""
    content = """import pytest


@pytest.fixture
def name():
    return 'test'

@pytest.fixture
def count():
    return 10

@pytest.fixture
def items():
    return []

"""
    test_file = tmp_path / "test_multiple.py"
    test_file.write_text(content)
    fixer = FixtureFixer()
    result = fixer.fix_fixture(test_file)

    assert result is True
    text = test_file.read_text()
    assert "def name() -> str:" in text
    assert "def count() -> int:" in text
    assert "def items() -> list[Any]:" in text




def test_fix_fixture_with_non_fixture_function(tmp_path: Path) -> None:
    """Test fix_fixture ignores non-fixture functions."""
    content = """import pytest


@pytest.fixture
def name():
    return 'test'

def regular_function():
    pass

"""
    test_file = tmp_path / "test_mixed.py"
    test_file.write_text(content)
    fixer = FixtureFixer()
    result = fixer.fix_fixture(test_file)

    assert result is True
    text = test_file.read_text()
    assert "def name() -> str:" in text
    assert "def regular_function():" in text




def test_fix_fixture_with_float_return(tmp_path: Path) -> None:
    """Test fix_fixture with a fixture returning a float."""
    content = """import pytest


@pytest.fixture
def ratio():
    return 3.14

"""
    test_file = tmp_path / "test_float.py"
    test_file.write_text(content)
    fixer = FixtureFixer()
    result = fixer.fix_fixture(test_file)

    assert result is True
    assert "def ratio() -> float:" in test_file.read_text()




def test_fix_fixture_with_bool_return(tmp_path: Path) -> None:
    """Test fix_fixture with a fixture returning a bool."""
    content = """import pytest


@pytest.fixture
def is_valid():
    return True

"""
    test_file = tmp_path / "test_bool.py"
    test_file.write_text(content)
    fixer = FixtureFixer()
    result = fixer.fix_fixture(test_file)

    assert result is True
    assert "def is_valid() -> bool:" in test_file.read_text()




def test_fix_fixture_with_complex_fixture_logs(tmp_path: Path) -> None:
    """Test that complex fixtures are logged to UNSOLVABLE_ISSUES.md."""
    content = """import pytest


@pytest.fixture
def complex_setup():
    result = []
    for i in range(10):
        result.append(i * 2)
    return result

"""
    test_file = tmp_path / "test_complex.py"
    test_file.write_text(content)
    fixer = FixtureFixer()

    with patch.object(fixer, "_log_complex_fixture") as mock_log:
        result = fixer.fix_fixture(test_file)
        assert result is False
        mock_log.assert_called_once()


def test_infer_fixture_type_from_return_node() -> None:
    """Test _infer_fixture_type extracts return value correctly."""
    fixer = FixtureFixer()

    source_code = """\
@pytest.fixture
def name():
    return 'test'
"""

    tree = cst.parse_module(source_code)
    func_def = tree.body[0]

    result = fixer._infer_fixture_type(func_def)

    assert result.success is True
    assert result.inferred_type == "str"


def test_infer_fixture_type_from_list_return() -> None:
    """Test _infer_fixture_type infers list type."""
    fixer = FixtureFixer()

    source_code = """\
@pytest.fixture
def items():
    return []
"""

    tree = cst.parse_module(source_code)
    func_def = tree.body[0]

    result = fixer._infer_fixture_type(func_def)

    assert result.success is True
    assert result.inferred_type == "list[Any]"


def test_infer_fixture_type_from_dict_return() -> None:
    """Test _infer_fixture_type infers dict type."""
    fixer = FixtureFixer()

    source_code = """\
@pytest.fixture
def config():
    return {}
"""

    tree = cst.parse_module(source_code)
    func_def = tree.body[0]

    result = fixer._infer_fixture_type(func_def)

    assert result.success is True
    assert result.inferred_type == "dict[str, Any]"


def test_infer_fixture_type_no_return_statement() -> None:
    """Test _infer_fixture_type handles missing return statement."""
    fixer = FixtureFixer()

    source_code = """\
@pytest.fixture
def setup():
    pass
"""

    tree = cst.parse_module(source_code)
    func_def = tree.body[0]

    result = fixer._infer_fixture_type(func_def)

    assert result.success is False
    assert result.reason == "No return statement"


def test_infer_fixture_type_no_return_value() -> None:
    """Test _infer_fixture_type handles return without value."""
    fixer = FixtureFixer()

    source_code = """\
@pytest.fixture
def teardown():
    return
"""

    tree = cst.parse_module(source_code)
    func_def = tree.body[0]

    result = fixer._infer_fixture_type(func_def)

    assert result.success is False
    assert result.reason == "No return value"


def test_infer_type_from_simple_string() -> None:
    """Test _infer_type_from_expression handles string literals."""
    fixer = FixtureFixer()

    expr = cst.SimpleString(value="'test'")
    inferred = fixer._infer_type_from_expression(expr)

    assert inferred == "str"


def test_infer_type_from_integer() -> None:
    """Test _infer_type_from_expression handles integer literals."""
    fixer = FixtureFixer()

    expr = cst.Integer(value="42")
    inferred = fixer._infer_type_from_expression(expr)

    assert inferred == "int"


def test_infer_type_from_float() -> None:
    """Test _infer_type_from_expression handles float literals."""
    fixer = FixtureFixer()

    expr = cst.Float(value="3.14")
    inferred = fixer._infer_type_from_expression(expr)

    assert inferred == "float"


def test_infer_type_from_name_none() -> None:
    """Test _infer_type_from_expression handles None literal."""
    fixer = FixtureFixer()

    expr = cst.Name(value="None")
    inferred = fixer._infer_type_from_expression(expr)

    assert inferred == "None"


def test_infer_type_from_list_literal() -> None:
    """Test _infer_type_from_expression handles list literals."""
    fixer = FixtureFixer()

    expr = cst.List(elements=[])
    inferred = fixer._infer_type_from_expression(expr)

    assert inferred == "list[Any]"


def test_infer_type_from_dict_literal() -> None:
    """Test _infer_type_from_expression handles dict literals."""
    fixer = FixtureFixer()

    expr = cst.Dict(elements=[])
    inferred = fixer._infer_type_from_expression(expr)

    assert inferred == "dict[str, Any]"


def test_infer_type_from_unsupported_returns_none() -> None:
    """Test _infer_type_from_expression returns None for unsupported types."""
    fixer = FixtureFixer()

    expr = cst.Call(
        func=cst.Name(value="some_function"),
        args=[],
    )
    inferred = fixer._infer_type_from_expression(expr)

    assert inferred is None


def test_has_fixture_decorator_with_pytest_fixture() -> None:
    """Test _has_fixture_decorator detects @pytest.fixture."""
    fixer = FixtureFixer()

    source_code = """\
@pytest.fixture
def name():
    return 'test'
"""

    tree = cst.parse_module(source_code)
    func_def = tree.body[0]

    assert fixer._has_fixture_decorator(func_def) is True


def test_has_fixture_decorator_with_simple_fixture() -> None:
    """Test _has_fixture_decorator detects @fixture."""
    fixer = FixtureFixer()

    source_code = """\
@fixture
def name():
    return 'test'
"""

    tree = cst.parse_module(source_code)
    func_def = tree.body[0]

    assert fixer._has_fixture_decorator(func_def) is True


def test_has_fixture_decorator_without_fixture() -> None:
    """Test _has_fixture_decorator rejects non-fixture functions."""
    fixer = FixtureFixer()

    source_code = """\
def regular_function():
    pass
"""

    tree = cst.parse_module(source_code)
    func_def = tree.body[0]

    assert fixer._has_fixture_decorator(func_def) is False




def test_log_complex_fixture_creates_file(tmp_path: Path) -> None:
    """Test _log_complex_fixture creates UNSOLVABLE_ISSUES.md."""
    fixer = FixtureFixer()
    unsolvable_file = tmp_path / "UNSOLVABLE_ISSUES.md"

    # Use inline context manager for test isolation - no hardcoded /tmp paths
    test_file = tmp_path / "test.py"
    
    fixer._log_complex_fixture("test_fixture", test_file, "complex pattern", output_path=unsolvable_file)

    assert unsolvable_file.exists()
    assert "test_fixture" in unsolvable_file.read_text()




def test_log_complex_fixture_appends_to_existing(tmp_path: Path) -> None:
    """Test _log_complex_fixture appends to existing UNSOLVABLE_ISSUES.md."""
    fixer = FixtureFixer()
    unsolvable_file = tmp_path / "UNSOLVABLE_ISSUES.md"
    existing_content = "# Unsolvable Fixtures\n\n"
    unsolvable_file.write_text(existing_content)

    # Use inline context manager for test isolation - no hardcoded /tmp paths
    test_file = tmp_path / "test.py"
    fixer._log_complex_fixture("test_fixture", test_file, "complex pattern", output_path=unsolvable_file)

    call_args = unsolvable_file.read_text()
    assert "# Unsolvable Fixtures" in call_args
    assert str(tmp_path / "test.py:test_fixture") in call_args


def test_parse_type_annotation_returns_cst() -> None:
    """Test parse_type_annotation returns CST expression."""
    result = parse_type_annotation("str")

    assert isinstance(result, cst.BaseExpression)


def test_parse_type_annotation_list() -> None:
    """Test parse_type_annotation handles list type."""
    result = parse_type_annotation("list[Any]")

    assert isinstance(result, cst.Subscript)


def test_simple_return_patterns_default_value() -> None:
    """Test simple_return_patterns has correct default values."""
    fixer = FixtureFixer()

    assert str in fixer.simple_return_patterns
    assert int in fixer.simple_return_patterns
    assert float in fixer.simple_return_patterns
    assert bool in fixer.simple_return_patterns


def test_fix_fixture_returns_false_when_no_changes(tmp_path: Path) -> None:
    """Test fix_fixture returns False when no fixtures need fixing."""
    content = """import pytest


@pytest.fixture
def name() -> str:
    return 'test'

"""
    test_file = tmp_path / "test_typed.py"
    test_file.write_text(content)
    fixer = FixtureFixer()
    result = fixer.fix_fixture(test_file)

    assert result is False
