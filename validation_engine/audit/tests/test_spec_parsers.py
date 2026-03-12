#!/usr/bin/env python3
"""Tests for SpecParser ABC and implementations."""

import pytest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

# Test imports will fail until we create the module
try:
    from opencode_pipelines.validation_engine.audit.spec_parser import (
        SpecParser,
        BaseSpecParser,
        PythonSpecParser,
        MarkdownSpecParser,
        SpecExtraction,
        ClassDefinition,
        ImportStatement,
        TypeHint,
    )
    PARSER_MODULE_AVAILABLE = True
except ImportError:
    PARSER_MODULE_AVAILABLE = False


@pytest.mark.skipif(
    not PARSER_MODULE_AVAILABLE,
    reason="spec_parser module not yet created"
)
class TestSpecParserABC:
    """Test SpecParser abstract base class."""

    def test_parser_interface_is_abstract(self):
        """Verify SpecParser cannot be instantiated directly."""
        with pytest.raises(TypeError):
            parser = SpecParser()  # type: ignore[abstract]

    def test_python_parser_supported_extensions(self):
        """Verify PythonSpecParser supports .py files."""
        parser = PythonSpecParser()
        extensions = parser.get_supported_extensions()
        assert ".py" in extensions

    def test_markdown_parser_supported_extensions(self):
        """Verify MarkdownSpecParser supports .md files."""
        parser = MarkdownSpecParser()
        extensions = parser.get_supported_extensions()
        assert ".md" in extensions


@pytest.mark.skipif(
    not PARSER_MODULE_AVAILABLE,
    reason="spec_parser module not yet created"
)
class TestPythonSpecParser:
    """Test Python spec parser implementation."""

    @pytest.fixture
    def sample_py_file(self, tmp_path: Path) -> Path:
        """Create a temporary Python file for testing."""
        py_file = tmp_path / "sample.py"
        py_file.write_text("""
class PipelineContext:
    '''Execution context for pipeline steps.'''
    
    state: dict
    metadata: str
    
    def get_state(self) -> dict:
        pass
    
    def set_state(self, data: dict) -> None:
        pass

from typing import Protocol

class StepProtocol(Protocol):
    def execute(self) -> bool:
        pass
""")
        return py_file

    @pytest.fixture
    def parser(self) -> PythonSpecParser:
        """Create a Python spec parser."""
        return PythonSpecParser()

    def test_parses_class_definitions(self, sample_py_file: Path, parser: PythonSpecParser):
        """Verify parser extracts class definitions from Python file."""
        extraction = parser.parse(sample_py_file)
        
        assert isinstance(extraction, SpecExtraction)
        assert len(extraction.classes) > 0
        
        # Should find PipelineContext and StepProtocol
        class_names = [cls.name for cls in extraction.classes]
        assert "PipelineContext" in class_names

    def test_parses_import_statements(self, sample_py_file: Path, parser: PythonSpecParser):
        """Verify parser extracts import statements."""
        extraction = parser.parse(sample_py_file)
        
        # Should find the typing import
        assert len(extraction.imports) > 0

    def test_extracts_class_fields(self, sample_py_file: Path, parser: PythonSpecParser):
        """Verify parser extracts class fields from annotations."""
        extraction = parser.parse(sample_py_file)
        
        pipeline_context = next(
            (cls for cls in extraction.classes if cls.name == "PipelineContext"), 
            None
        )
        
        assert pipeline_context is not None
        assert "state" in pipeline_context.fields
        assert "metadata" in pipeline_context.fields

    def test_extracts_class_methods(self, sample_py_file: Path, parser: PythonSpecParser):
        """Verify parser extracts method names."""
        extraction = parser.parse(sample_py_file)
        
        pipeline_context = next(
            (cls for cls in extraction.classes if cls.name == "PipelineContext"), 
            None
        )
        
        assert pipeline_context is not None
        assert "get_state" in pipeline_context.methods
        assert "set_state" in pipeline_context.methods

    def test_produces_valid_spec_extraction(self, sample_py_file: Path, parser: PythonSpecParser):
        """Verify output matches SpecExtraction schema."""
        extraction = parser.parse(sample_py_file)
        
        # Verify all required fields exist
        assert hasattr(extraction, "classes")
        assert hasattr(extraction, "imports")
        assert hasattr(extraction, "type_hints")
        assert hasattr(extraction, "context_accesses")
        assert hasattr(extraction, "code_blocks")
        assert hasattr(extraction, "source_path")
        assert hasattr(extraction, "file_type")

    def test_file_type_is_python(self, sample_py_file: Path, parser: PythonSpecParser):
        """Verify file type is marked as python."""
        extraction = parser.parse(sample_py_file)
        assert extraction.file_type == "python"


@pytest.mark.skipif(
    not PARSER_MODULE_AVAILABLE,
    reason="spec_parser module not yet created"
)
class TestMarkdownSpecParser:
    """Test Markdown spec parser implementation using marko library."""

    @pytest.fixture
    def sample_md_file(self, tmp_path: Path) -> Path:
        """Create a temporary Markdown file with Python code blocks for testing."""
        md_file = tmp_path / "sample.md"
        
        # Use explicit newline characters to avoid triple-backtick conflicts
        content = (
            "# Orchestration Specification\n\n"
            "This document describes the orchestration pipeline.\n\n"
            "## PipelineContext\n\n"
            "The context class stores execution state.\n\n"
            "```python\nclass PipelineContext:\n"
            "    '''Execution context for pipeline steps.'''\n\n"
            "    state: dict\n    metadata: str\n\n"
            "    def get_state(self) -> dict:\n        pass\n\n"
            "    def set_state(self, data: dict) -> None:\n        pass\n```\n\n"
            "## StepProtocol\n\nA protocol definition.\n\n"
            "```python\nfrom typing import Protocol\n\nclass StepProtocol(Protocol):\n"
            '    """Protocol for step execution."""\n\n    def execute(self) -> bool:\n        pass\n```\n'
        )
        
        md_file.write_text(content)
        return md_file

    @pytest.fixture
    def parser(self) -> MarkdownSpecParser:
        """Create a markdown spec parser."""
        return MarkdownSpecParser()

    def test_extracts_code_blocks(self, sample_md_file: Path, parser: MarkdownSpecParser):
        """Verify markdown parser extracts Python code blocks correctly."""
        extraction = parser.parse(sample_md_file)
        
        assert isinstance(extraction, SpecExtraction)
        # Should have at least 2 code blocks (PipelineContext and StepProtocol)
        assert len(extraction.code_blocks) >= 2

    def test_parses_python_in_markdown(self, sample_md_file: Path, parser: MarkdownSpecParser):
        """Verify Python code in markdown is parsed for classes."""
        extraction = parser.parse(sample_md_file)
        
        # Should find PipelineContext and StepProtocol from code blocks
        class_names = [cls.name for cls in extraction.classes]
        assert "PipelineContext" in class_names
        assert "StepProtocol" in class_names

    def test_produces_valid_spec_extraction(self, sample_md_file: Path, parser: MarkdownSpecParser):
        """Verify output matches SpecExtraction schema."""
        extraction = parser.parse(sample_md_file)
        
        # Verify all required fields exist
        assert hasattr(extraction, "classes")
        assert hasattr(extraction, "imports")
        assert hasattr(extraction, "type_hints")
        assert hasattr(extraction, "context_accesses")
        assert hasattr(extraction, "code_blocks")
        assert hasattr(extraction, "source_path")
        assert hasattr(extraction, "file_type")

    def test_file_type_is_markdown(self, sample_md_file: Path, parser: MarkdownSpecParser):
        """Verify file type is marked as markdown."""
        extraction = parser.parse(sample_md_file)
        assert extraction.file_type == "markdown"


@pytest.mark.skipif(
    not PARSER_MODULE_AVAILABLE,
    reason="spec_parser module not yet created"
)
class TestSpecExtraction:
    """Test SpecExtraction data structure."""

    def test_spec_extraction_has_all_fields(self):
        """Verify SpecExtraction has all required fields."""
        extraction = SpecExtraction(
            classes=[],
            imports=[],
            type_hints=[],
            context_accesses=[],
            code_blocks=[],
            source_path=Path("test.md"),
            file_type="markdown"
        )
        
        assert extraction.classes == []
        assert extraction.imports == []
        assert extraction.type_hints == []
        assert extraction.context_accesses == []
        assert extraction.code_blocks == []
        assert extraction.source_path.name == "test.md"
        assert extraction.file_type == "markdown"


@pytest.mark.skipif(
    not PARSER_MODULE_AVAILABLE,
    reason="spec_parser module not yet created"
)
class TestClassDefinition:
    """Test ClassDefinition data structure."""

    def test_class_definition_structure(self):
        """Verify ClassDefinition has all required fields."""
        cls_def = ClassDefinition(
            name="PipelineContext",
            line_number=10,
            bases=[],
            methods=["get_state", "set_state"],
            fields={"state": "dict", "metadata": "str"},
            type_hints={}
        )
        
        assert cls_def.name == "PipelineContext"
        assert cls_def.line_number == 10
        assert cls_def.bases == []
        assert cls_def.methods == ["get_state", "set_state"]
        assert cls_def.fields == {"state": "dict", "metadata": "str"}


@pytest.mark.skipif(
    not PARSER_MODULE_AVAILABLE,
    reason="spec_parser module not yet created"
)
class TestImportStatement:
    """Test ImportStatement data structure."""

    def test_import_statement_structure(self):
        """Verify ImportStatement has all required fields."""
        imp = ImportStatement(
            module="typing",
            names=["Protocol"],
            line_number=5
        )
        
        assert imp.module == "typing"
        assert imp.names == ["Protocol"]
        assert imp.line_number == 5


@pytest.mark.skipif(
    not PARSER_MODULE_AVAILABLE,
    reason="spec_parser module not yet created"
)
class TestTypeHint:
    """Test TypeHint data structure."""

    def test_type_hint_structure(self):
        """Verify TypeHint has all required fields."""
        hint = TypeHint(
            name="state",
            line_number=15,
            context="param",
            type_annotation="dict"
        )
        
        assert hint.name == "state"
        assert hint.line_number == 15
        assert hint.context == "param"
        assert hint.type_annotation == "dict"