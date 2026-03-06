"""Tests for TestFixtureFixer with full type annotations."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import libcst as cst
import pytest

from opencode_pipelines.standards_enforcer.steps.fixture_type_inference import (
    FixtureTypeInferenceResult,
    TestFixtureFixer,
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


@patch("pathlib.Path.read_text")
@patch("pathlib.Path.write_text")
def test_fix_fixture_with_simple_string_return(
    mock_write: MagicMock, mock_read: MagicMock
) -> None:
    """Test fix_fixture with a fixture returning a string."""
    mock_read.return_value = """\
import pytest


@pytest.fixture
def name():
    return 'test'

"""

    test_file = Path("/tmp/test_simple.py")
    fixer = TestFixtureFixer()
    result = fixer.fix_fixture(test_file)

    assert result is True


@patch("pathlib.Path.read_text")
@patch("pathlib.Path.write_text")
def test_fix_fixture_with_int_return(
    mock_write: MagicMock, mock_read: MagicMock
) -> None:
    """Test fix_fixture with a fixture returning an int."""
    mock_read.return_value = """\
import pytest


@pytest.fixture
def count():
    return 42

"""

    test_file = Path("/tmp/test_int.py")
    fixer = TestFixtureFixer()
    result = fixer.fix_fixture(test_file)

    assert result is True


@patch("pathlib.Path.read_text")
@patch("pathlib.Path.write_text")
def test_fix_fixture_with_list_return(
    mock_write: MagicMock, mock_read: MagicMock
) -> None:
    """Test fix_fixture with a fixture returning an empty list."""
    mock_read.return_value = """\
import pytest


@pytest.fixture
def items():
    return []

"""

    test_file = Path("/tmp/test_list.py")
    fixer = TestFixtureFixer()
    result = fixer.fix_fixture(test_file)

    assert result is True


@patch("pathlib.Path.read_text")
@patch("pathlib.Path.write_text")
def test_fix_fixture_with_dict_return(
    mock_write: MagicMock, mock_read: MagicMock
) -> None:
    """Test fix_fixture with a fixture returning an empty dict."""
    mock_read.return_value = """\
import pytest


@pytest.fixture
def config():
    return {}

"""

    test_file = Path("/tmp/test_dict.py")
    fixer = TestFixtureFixer()
    result = fixer.fix_fixture(test_file)

    assert result is True


@patch("pathlib.Path.read_text")
@patch("pathlib.Path.write_text")
def test_fix_fixture_with_no_return(
    mock_write: MagicMock, mock_read: MagicMock
) -> None:
    """Test fix_fixture with a fixture that has no return statement."""
    mock_read.return_value = """\
import pytest


@pytest.fixture
def setup():
    pass

"""

    test_file = Path("/tmp/test_no_return.py")
    fixer = TestFixtureFixer()
    result = fixer.fix_fixture(test_file)

    assert result is False


@patch("pathlib.Path.read_text")
@patch("pathlib.Path.write_text")
def test_fix_fixture_with_none_return(
    mock_write: MagicMock, mock_read: MagicMock
) -> None:
    """Test fix_fixture with a fixture returning None."""
    mock_read.return_value = """\
import pytest


@pytest.fixture
def teardown():
    return None

"""

    test_file = Path("/tmp/test_none.py")
    fixer = TestFixtureFixer()
    result = fixer.fix_fixture(test_file)

    assert result is True


@patch("pathlib.Path.read_text")
@patch("pathlib.Path.write_text")
def test_fix_fixture_with_multiple_fixtures(
    mock_write: MagicMock, mock_read: MagicMock
) -> None:
    """Test fix_fixture with multiple fixtures in one file."""
    mock_read.return_value = """\
import pytest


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

    test_file = Path("/tmp/test_multiple.py")
    fixer = TestFixtureFixer()
    result = fixer.fix_fixture(test_file)

    assert result is True


@patch("pathlib.Path.read_text")
@patch("pathlib.Path.write_text")
def test_fix_fixture_with_non_fixture_function(
    mock_write: MagicMock, mock_read: MagicMock
) -> None:
    """Test fix_fixture ignores non-fixture functions."""
    mock_read.return_value = """\
import pytest


@pytest.fixture
def name():
    return 'test'

def regular_function():
    pass

"""

    test_file = Path("/tmp/test_mixed.py")
    fixer = TestFixtureFixer()
    result = fixer.fix_fixture(test_file)

    assert result is True


@patch("pathlib.Path.read_text")
@patch("pathlib.Path.write_text")
def test_fix_fixture_with_float_return(
    mock_write: MagicMock, mock_read: MagicMock
) -> None:
    """Test fix_fixture with a fixture returning a float."""
    mock_read.return_value = """\
import pytest


@pytest.fixture
def ratio():
    return 3.14

"""

    test_file = Path("/tmp/test_float.py")
    fixer = TestFixtureFixer()
    result = fixer.fix_fixture(test_file)

    assert result is True


@patch("pathlib.Path.read_text")
@patch("pathlib.Path.write_text")
def test_fix_fixture_with_bool_return(
    mock_write: MagicMock, mock_read: MagicMock
) -> None:
    """Test fix_fixture with a fixture returning a bool."""
    mock_read.return_value = """\
import pytest


@pytest.fixture
def is_valid():
    return True

"""

    test_file = Path("/tmp/test_bool.py")
    fixer = TestFixtureFixer()
    result = fixer.fix_fixture(test_file)

    assert result is True


@patch("pathlib.Path.read_text")
@patch("pathlib.Path.write_text")
def test_fix_fixture_with_complex_fixture_logs(
    mock_write: MagicMock, mock_read: MagicMock
) -> None:
    """Test that complex fixtures are logged to UNSOLVABLE_ISSUES.md."""
    mock_read.return_value = """\
import pytest


@pytest.fixture
def complex_setup():
    result = []
    for i in range(10):
        result.append(i * 2)
    return result

"""

    test_file = Path("/tmp/test_complex.py")
    fixer = TestFixtureFixer()

    with patch.object(fixer, "_log_complex_fixture") as mock_log:
        result = fixer.fix_fixture(test_file)
        assert result is False
        mock_log.assert_called_once()


def test_infer_fixture_type_from_return_node() -> None:
    """Test _infer_fixture_type extracts return value correctly."""
    fixer = TestFixtureFixer()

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
    fixer = TestFixtureFixer()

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
    fixer = TestFixtureFixer()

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
    fixer = TestFixtureFixer()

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
    fixer = TestFixtureFixer()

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
    fixer = TestFixtureFixer()

    expr = cst.SimpleString(value="'test'")
    inferred = fixer._infer_type_from_expression(expr)

    assert inferred == "str"


def test_infer_type_from_integer() -> None:
    """Test _infer_type_from_expression handles integer literals."""
    fixer = TestFixtureFixer()

    expr = cst.Integer(value="42")
    inferred = fixer._infer_type_from_expression(expr)

    assert inferred == "int"


def test_infer_type_from_float() -> None:
    """Test _infer_type_from_expression handles float literals."""
    fixer = TestFixtureFixer()

    expr = cst.Float(value="3.14")
    inferred = fixer._infer_type_from_expression(expr)

    assert inferred == "float"


def test_infer_type_from_name_none() -> None:
    """Test _infer_type_from_expression handles None literal."""
    fixer = TestFixtureFixer()

    expr = cst.Name(value="None")
    inferred = fixer._infer_type_from_expression(expr)

    assert inferred == "None"


def test_infer_type_from_list_literal() -> None:
    """Test _infer_type_from_expression handles list literals."""
    fixer = TestFixtureFixer()

    expr = cst.List(elements=[])
    inferred = fixer._infer_type_from_expression(expr)

    assert inferred == "list[Any]"


def test_infer_type_from_dict_literal() -> None:
    """Test _infer_type_from_expression handles dict literals."""
    fixer = TestFixtureFixer()

    expr = cst.Dict(elements=[])
    inferred = fixer._infer_type_from_expression(expr)

    assert inferred == "dict[str, Any]"


def test_infer_type_from_unsupported_returns_none() -> None:
    """Test _infer_type_from_expression returns None for unsupported types."""
    fixer = TestFixtureFixer()

    expr = cst.Call(
        func=cst.Name(value="some_function"),
        args=[],
    )
    inferred = fixer._infer_type_from_expression(expr)

    assert inferred is None


def test_has_fixture_decorator_with_pytest_fixture() -> None:
    """Test _has_fixture_decorator detects @pytest.fixture."""
    fixer = TestFixtureFixer()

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
    fixer = TestFixtureFixer()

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
    fixer = TestFixtureFixer()

    source_code = """\
def regular_function():
    pass
"""

    tree = cst.parse_module(source_code)
    func_def = tree.body[0]

    assert fixer._has_fixture_decorator(func_def) is False


@patch("pathlib.Path.read_text")
@patch("pathlib.Path.write_text")
def test_log_complex_fixture_creates_file(
    mock_write: MagicMock, mock_read: MagicMock
) -> None:
    """Test _log_complex_fixture creates UNSOLVABLE_ISSUES.md."""
    fixer = TestFixtureFixer()

    with patch.object(Path, "exists", return_value=False):
        test_file = Path("/tmp/test.py")
        fixer._log_complex_fixture("test_fixture", test_file, "complex pattern")

        mock_write.assert_called_once()


@patch("pathlib.Path.read_text")
@patch("pathlib.Path.write_text")
def test_log_complex_fixture_appends_to_existing(
    mock_write: MagicMock, mock_read: MagicMock
) -> None:
    """Test _log_complex_fixture appends to existing UNSOLVABLE_ISSUES.md."""
    fixer = TestFixtureFixer()

    existing_content = "# Unsolvable Fixtures\n\n"
    mock_read.return_value = existing_content

    test_file = Path("/tmp/test.py")
    fixer._log_complex_fixture("test_fixture", test_file, "complex pattern")

    call_args = mock_write.call_args[0][0]
    assert "# Unsolvable Fixtures" in call_args
    assert "/tmp/test.py:test_fixture" in call_args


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
    fixer = TestFixtureFixer()

    assert str in fixer.simple_return_patterns
    assert int in fixer.simple_return_patterns
    assert float in fixer.simple_return_patterns
    assert bool in fixer.simple_return_patterns


def test_fix_fixture_returns_false_when_no_changes() -> None:
    """Test fix_fixture returns False when no fixtures need fixing."""
    with patch("pathlib.Path.read_text") as mock_read, \
         patch("pathlib.Path.write_text") as mock_write:

        mock_read.return_value = """\
import pytest


@pytest.fixture
def name() -> str:
    return 'test'

"""

        test_file = Path("/tmp/test_typed.py")
        fixer = TestFixtureFixer()
        result = fixer.fix_fixture(test_file)

        assert result is False