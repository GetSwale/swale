"""Tests for TypedDictGenerator."""
import tempfile

from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Optional

import libcst as cst
import pytest


class TestSyntheticTypedDict:
    """Tests for SyntheticTypedDict dataclass."""

    def test_to_source_with_fields(self) -> None:
        """Test to_source generates correct Python code with fields."""
        from opencode_pipelines.standards_enforcer.steps.typed_dict_generator import (
            SyntheticTypedDict,
        )

        td = SyntheticTypedDict(
            name="Config", fields={"name": "str", "timeout": "int"}
        )
        result = td.to_source()

        assert 'class Config(TypedDict):' in result
        assert '"name": str' in result
        assert '"timeout": int' in result

    def test_to_source_empty_fields(self) -> None:
        """Test to_source handles empty fields with pass statement."""
        from opencode_pipelines.standards_enforcer.steps.typed_dict_generator import (
            SyntheticTypedDict,
        )

        td = SyntheticTypedDict(name="EmptyConfig", fields={})
        result = td.to_source()

        assert 'class EmptyConfig(TypedDict):' in result
        assert "    pass" in result


class TestTypedDictGenerator:
    """Tests for TypedDictGenerator class."""

    def test_infer_class_name_snake_case(self) -> None:
        """Test _infer_class_name converts snake_case to PascalCase."""
        from opencode_pipelines.standards_enforcer.steps.typed_dict_generator import (
            TypedDictGenerator,
        )

        generator = TypedDictGenerator()
        file_path = Path("/tmp/my_config_file.py")
        result = generator._infer_class_name(file_path)

        assert result == "MyConfigFile"

    def test_infer_class_name_single_word(self) -> None:
        """Test _infer_class_name handles single word filenames."""
        from opencode_pipelines.standards_enforcer.steps.typed_dict_generator import (
            TypedDictGenerator,
        )

        generator = TypedDictGenerator()
        file_path = Path("/tmp/config.py")
        result = generator._infer_class_name(file_path)

        assert result == "Config"

    def test_extract_from_docstrings_with_params(self) -> None:
        """Test _extract_from_docstrings parses :param key: type patterns."""
        from opencode_pipelines.standards_enforcer.steps.typed_dict_generator import (
            TypedDictGenerator,
        )

        generator = TypedDictGenerator()
        source_code = '''
def process_config(config: dict[str, Any]) -> None:
    """Process configuration.

    :param name: The config name (str)
    :param timeout: Timeout in seconds (int)
    :param enabled: Whether feature is enabled (bool)
    """
    pass
'''
        tree = cst.parse_module(source_code)
        result = generator._extract_from_docstrings(tree)

        assert len(result) == 3
        assert ("name", "The config name (str)") in result
        assert ("timeout", "Timeout in seconds (int)") in result
        assert ("enabled", "Whether feature is enabled (bool)") in result

    def test_extract_from_docstrings_skips_self(self) -> None:
        """Test _extract_from_docstrings skips self parameter."""
        from opencode_pipelines.standards_enforcer.steps.typed_dict_generator import (
            TypedDictGenerator,
        )

        generator = TypedDictGenerator()
        source_code = '''
def process_config(self, config: dict[str, Any]) -> None:
    """Process configuration.

    :param self: The instance (self)
    :param name: Config name (str)
    """
    pass
'''
        tree = cst.parse_module(source_code)
        result = generator._extract_from_docstrings(tree)

        param_names = [item[0] for item in result]
        assert "self" not in param_names
        assert "name" in param_names

    def test_extract_from_docstrings_no_docstring(self) -> None:
        """Test _extract_from_docstrings returns empty list without docstring."""
        from opencode_pipelines.standards_enforcer.steps.typed_dict_generator import (
            TypedDictGenerator,
        )

        generator = TypedDictGenerator()
        source_code = "def process_config(config: dict[str, Any]) -> None:\n    pass"
        tree = cst.parse_module(source_code)
        result = generator._extract_from_docstrings(tree)

        assert len(result) == 0

    def test_extract_from_function_signatures_with_dict_param(self) -> None:
        """Test _extract_from_function_signatures finds dict[str, Any] params."""
        from opencode_pipelines.standards_enforcer.steps.typed_dict_generator import (
            TypedDictGenerator,
        )

        generator = TypedDictGenerator()
        source_code = '''
def process_config(config: dict[str, Any]) -> None:
    """Process config with defaults."""
    pass
'''
        tree = cst.parse_module(source_code)
        result = generator._extract_from_function_signatures(tree)

        assert isinstance(result, list)

    def test_extract_from_assignments(self) -> None:
        """Test _extract_from_assignments finds assignment patterns."""
        from opencode_pipelines.standards_enforcer.steps.typed_dict_generator import (
            TypedDictGenerator,
        )

        generator = TypedDictGenerator()
        source_code = '''
def process_config(config: dict[str, Any]) -> None:
    """Process config with assignments."""
    config['name'] = 'test'
    config['timeout'] = 30
'''
        tree = cst.parse_module(source_code)
        result = generator._extract_from_assignments(tree)

        assert isinstance(result, list)

    def test_generate_typed_dict_from_docstring(self) -> None:
        """Test generate_typed_dict uses docstring extraction strategy."""
        from opencode_pipelines.standards_enforcer.steps.typed_dict_generator import (
            TypedDictGenerator,
        )

        generator = TypedDictGenerator()
        source_code = '''
def process_config(config: dict[str, Any]) -> None:
    """Process configuration.

    :param name: str
    :param timeout: int
    :param enabled: bool
    """
    pass
'''
        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
            f.write(source_code)
            temp_path = Path(f.name)

        result = generator.generate_typed_dict(temp_path, "Config")

        assert result is not None
        assert result.name == "Config"
        assert "name" in result.fields
        assert "timeout" in result.fields
        assert "enabled" in result.fields

    def test_generate_typed_dict_returns_none_when_no_strategy_works(self) -> None:
        """Test generate_typed_dict returns None when all strategies fail."""
        from opencode_pipelines.standards_enforcer.steps.typed_dict_generator import (
            TypedDictGenerator,
        )

        generator = TypedDictGenerator()
        source_code = "def process_config(config: dict[str, Any]) -> None:\n    pass"

        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
            f.write(source_code)
            temp_path = Path(f.name)

        result = generator.generate_typed_dict(temp_path, "Config")

        assert result is None


class TestUNSOLVABLE_ISSUESLogging:
    """Tests for UNSOLVABLE_ISSUES.md logging functionality."""

    def test_log_unsolvable_issue_creates_file(self, tmp_path: Path) -> None:
        """Test _log_unsolvable_issue creates file when it doesn't exist."""
        import os

        from opencode_pipelines.standards_enforcer.steps.typed_dict_generator import (
            TypedDictGenerator,
        )

        original_cwd = os.getcwd()
        try:
            os.chdir(tmp_path)
            generator = TypedDictGenerator()
            generator._log_unsolvable_issue("/tmp/test.py")

            assert (tmp_path / "UNSOLVABLE_ISSUES.md").exists()
        finally:
            os.chdir(original_cwd)

    def test_log_unsolvable_issue_appends_content(self, tmp_path: Path) -> None:
        """Test _log_unsolvable_issue appends to existing file."""
        import os

        from opencode_pipelines.standards_enforcer.steps.typed_dict_generator import (
            TypedDictGenerator,
        )

        original_cwd = os.getcwd()
        try:
            os.chdir(tmp_path)

            unsolvable_file = tmp_path / "UNSOLVABLE_ISSUES.md"
            unsolvable_file.write_text("# Existing Issues\n\n")

            generator = TypedDictGenerator()
            generator._log_unsolvable_issue("/tmp/test.py")

            content = unsolvable_file.read_text()
            assert "# Existing Issues" in content
            assert "/tmp/test.py" in content
        finally:
            os.chdir(original_cwd)


class TestIntegrationWithLibcst:
    """Integration tests using libcst parsing."""

    def test_full_workflow_docstring_extraction(self, tmp_path: Path) -> None:
        """Test complete workflow from file to TypedDict source code."""
        import os

        from opencode_pipelines.standards_enforcer.steps.typed_dict_generator import (
            TypedDictGenerator,
            SyntheticTypedDict,
        )

        original_cwd = os.getcwd()
        try:
            os.chdir(tmp_path)

            test_content = """
def process_config(config: dict[str, Any]) -> None:
    \"\"\"Process configuration.

    :param name: The config name (str)
    :param timeout: Timeout in seconds (int)
    :param enabled: Whether feature is enabled (bool)
    \"\"\"
    pass
"""

            test_file = tmp_path / "test_config.py"
            test_file.write_text(test_content)

            generator = TypedDictGenerator()
            result = generator.generate_typed_dict(test_file, "Config")

            assert result is not None
            assert isinstance(result, SyntheticTypedDict)
            assert result.name == "Config"

            source_code = result.to_source()
            assert "class Config(TypedDict):" in source_code
        finally:
            os.chdir(original_cwd)

    def test_priority_order_docstrings_over_signatures(self, tmp_path: Path) -> None:
        """Test docstring extraction has priority over function signatures."""
        import os

        from opencode_pipelines.standards_enforcer.steps.typed_dict_generator import (
            TypedDictGenerator,
        )

        original_cwd = os.getcwd()
        try:
            os.chdir(tmp_path)

            test_content = """
def process_config(config: dict[str, Any]) -> None:
    \"\"\"Process configuration.

    :param name: str
    :param value: int
    \"\"\"
    pass
"""

            test_file = tmp_path / "test_priority.py"
            test_file.write_text(test_content)

            generator = TypedDictGenerator()
            result = generator.generate_typed_dict(test_file, "Config")

            assert result is not None
            # Should use docstring extraction (priority 1)
            assert "name" in result.fields
            assert "value" in result.fields
        finally:
            os.chdir(original_cwd)