#!/usr/bin/env python3
"""Unified spec parser interface for Python and Markdown files.

This module provides a strict ABC interface for parsing different specification file types,
enabling joint violation detection across .py and .md files with consistent logic.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal


@dataclass
class ClassDefinition:
    """A class definition extracted from a spec file."""

    name: str
    line_number: int
    bases: list[str] = field(default_factory=list)
    methods: list[str] = field(default_factory=list)
    fields: dict[str, str] = field(default_factory=dict)
    type_hints: dict[str, str] = field(default_factory=dict)


@dataclass
class ImportStatement:
    """An import statement from a spec file."""

    module: str
    names: list[str] = field(default_factory=list)
    line_number: int = 0


@dataclass
class TypeHint:
    """A type hint found in a spec file."""

    name: str
    line_number: int
    context: Literal["param", "return", "annotation"]
    type_annotation: str


@dataclass
class SpecExtraction:
    """Unified intermediate representation for all spec file types.

    All violation detectors operate on this common IR regardless of source format.
    """

    classes: list[ClassDefinition] = field(default_factory=list)
    imports: list[ImportStatement] = field(default_factory=list)
    type_hints: list[TypeHint] = field(default_factory=list)
    context_accesses: list[tuple[str, int]] = field(default_factory=list)
    code_blocks: list[str] = field(default_factory=list)
    source_path: Path = field(default_factory=Path)
    file_type: Literal["python", "markdown"] = "python"


class SpecParser(ABC):
    """Abstract base class for all spec parsers.

    Strict interface that all parser implementations must follow.
    Enables polymorphic usage across different file types.
    """

    @abstractmethod
    def parse(self, spec_path: Path) -> SpecExtraction:
        """Parse a spec file into unified IR.

        Args:
            spec_path: Path to the specification file to parse.

        Returns:
            SpecExtraction containing parsed classes, imports, and code blocks.
        """
        pass

    @abstractmethod
    def get_supported_extensions(self) -> list[str]:
        """Return supported file extensions."""
        pass


class BaseSpecParser(ABC):
    """Base class providing shared parsing utilities for all spec parsers."""

    def _extract_annotation_str(self, node: any) -> str:  # type: ignore[type-arg]
        """Convert AST annotation to string representation.

        Handles Name, Subscript (generics), Attribute, Constant, and Tuple nodes.
        """
        import ast

        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Subscript):
            value = self._extract_annotation_str(node.value)
            slice_val = self._extract_annotation_str(node.slice)
            return f"{value}[{slice_val}]"
        if isinstance(node, ast.Attribute):
            value = self._extract_annotation_str(node.value)
            return f"{value}.{node.attr}"
        if isinstance(node, ast.Constant):
            return str(node.value)
        if isinstance(node, ast.Tuple):
            elts = [self._extract_annotation_str(e) for e in node.elts]
            return ", ".join(elts)
        return "Any"

    def _is_protocol_class(self, node: any) -> bool:  # type: ignore[type-arg]
        """Check if an AST class node represents a Protocol."""
        import ast

        for base in node.bases:
            if isinstance(base, ast.Name) and base.id == "Protocol":
                return True
        return False


class PythonSpecParser(BaseSpecParser):
    """Python spec parser using AST analysis.

    Parses .py files to extract class definitions, imports, and type hints.
    Uses Python's built-in ast module for robust parsing.
    """

    def parse(self, spec_path: Path) -> SpecExtraction:
        """Parse a Python file into unified IR."""
        import ast

        content = spec_path.read_text()
        tree = ast.parse(content, filename=str(spec_path))

        classes: list[ClassDefinition] = []
        imports: list[ImportStatement] = []
        type_hints: list[TypeHint] = []

        for node in ast.walk(tree):
            # Extract class definitions
            if isinstance(node, ast.ClassDef):
                bases: list[str] = []
                methods: list[str] = []
                fields: dict[str, str] = {}

                for base in node.bases:
                    if isinstance(base, ast.Name):
                        bases.append(base.id)
                    elif isinstance(base, ast.Subscript):
                        if isinstance(base.value, ast.Name):
                            bases.append(base.value.id)

                for item in node.body:
                    if isinstance(item, ast.FunctionDef) and not item.name.startswith(
                        "_"
                    ):
                        methods.append(item.name)

                # Extract dataclass fields or __slots__
                has_dataclass = any(
                    isinstance(d, ast.Name) and d.id == "dataclass"
                    for d in node.decorator_list
                )

                if has_dataclass:
                    for item in node.body:
                        if isinstance(item, ast.AnnAssign):
                            if isinstance(item.target, ast.Name):
                                field_name = item.target.id
                                field_type = "Any"
                                if item.annotation:
                                    field_type = self._extract_annotation_str(
                                        item.annotation
                                    )
                                fields[field_name] = field_type

                # Also extract fields from classes with __slots__ or type annotations (for markdown specs)
                for item in node.body:
                    if isinstance(item, ast.AnnAssign):
                        if isinstance(item.target, ast.Name):
                            field_name = item.target.id
                            field_type = "Any"
                            if item.annotation:
                                field_type = self._extract_annotation_str(
                                    item.annotation
                                )
                            fields[field_name] = field_type

                class_def = ClassDefinition(
                    name=node.name,
                    line_number=node.lineno,
                    bases=bases,
                    methods=methods,
                    fields=fields,
                    type_hints={},
                )
                classes.append(class_def)

            # Extract imports
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append(
                        ImportStatement(
                            module=alias.name,
                            names=[alias.asname if alias.asname else alias.name],
                            line_number=node.lineno,
                        )
                    )

            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                names = [alias.name for alias in node.names]
                imports.append(
                    ImportStatement(module=module, names=names, line_number=node.lineno)
                )

        return SpecExtraction(
            classes=classes,
            imports=imports,
            type_hints=type_hints,
            context_accesses=[],
            code_blocks=[],
            source_path=spec_path,
            file_type="python",
        )

    def get_supported_extensions(self) -> list[str]:
        """Return supported file extensions."""
        return [".py"]


class MarkdownSpecParser(BaseSpecParser):
    """Markdown spec parser using marko library.

    Parses .md files to extract Python code blocks and analyze them as specs.
    Uses the marko markdown parsing library for robust extraction.
    """

    def __init__(self) -> None:
        import marko  # type: ignore[import-untyped]
        from marko.block import FencedCode  # type: ignore[import-untyped]

        self.marko = marko
        self.FencedCode = FencedCode

    def parse(self, spec_path: Path) -> SpecExtraction:
        """Parse a Markdown file into unified IR."""
        content = spec_path.read_text()
        doc = self.marko.parse(content)

        classes: list[ClassDefinition] = []
        imports: list[ImportStatement] = []
        type_hints: list[TypeHint] = []
        code_blocks: list[str] = []

        # Recursively find all code blocks
        for element in doc.children:
            self._extract_from_element(
                element, classes, imports, type_hints, code_blocks
            )

        return SpecExtraction(
            classes=classes,
            imports=imports,
            type_hints=type_hints,
            context_accesses=[],
            code_blocks=code_blocks,
            source_path=spec_path,
            file_type="markdown",
        )

    def _extract_from_element(
        self,
        element: any,
        classes: list[ClassDefinition],  # type: ignore[type-arg]
        imports: list[ImportStatement],
        type_hints: list[TypeHint],
        code_blocks: list[str],
    ) -> None:
        """Recursively extract content from markdown elements."""
        import ast

        # Handle code blocks (marko uses FencedCode for ``` blocks)
        if isinstance(element, self.FencedCode):
            raw_text = element.children[0] if element.children else None

            # Extract actual text from RawText node
            if hasattr(raw_text, "children") and raw_text.children:
                code_content = "".join(str(c) for c in raw_text.children)
            elif raw_text is not None:
                code_content = str(raw_text)
            else:
                code_content = ""

            # Only parse Python code blocks (marko uses 'lang' attribute)
            if element.lang in ("python", "py"):
                code_blocks.append(code_content)

                try:
                    tree = ast.parse(code_content, filename="<markdown>")

                    for node in ast.walk(tree):
                        # Extract classes from code block
                        if isinstance(node, ast.ClassDef):
                            bases: list[str] = []
                            methods: list[str] = []
                            fields: dict[str, str] = {}

                            for base in node.bases:
                                if isinstance(base, ast.Name):
                                    bases.append(base.id)
                                elif isinstance(base, ast.Subscript):
                                    if isinstance(base.value, ast.Name):
                                        bases.append(base.value.id)

                            for item in node.body:
                                if isinstance(
                                    item, ast.FunctionDef
                                ) and not item.name.startswith("_"):
                                    methods.append(item.name)

                            has_dataclass = any(
                                isinstance(d, ast.Name) and d.id == "dataclass"
                                for d in getattr(node, "decorator_list", [])
                            )

                            # Extract fields from dataclasses or annotated assignments (for markdown specs)
                            if has_dataclass:
                                for item in node.body:
                                    if isinstance(item, ast.AnnAssign):
                                        if isinstance(item.target, ast.Name):
                                            field_name = item.target.id
                                            field_type = "Any"
                                            if item.annotation:
                                                field_type = (
                                                    self._extract_annotation_str(
                                                        item.annotation
                                                    )
                                                )
                                            fields[field_name] = field_type

                            # Also extract type-annotated fields from non-dataclass classes (common in markdown specs)
                            for item in node.body:
                                if isinstance(item, ast.AnnAssign):
                                    if isinstance(item.target, ast.Name):
                                        field_name = item.target.id
                                        field_type = "Any"
                                        if item.annotation:
                                            field_type = self._extract_annotation_str(
                                                item.annotation
                                            )
                                        fields[field_name] = field_type

                            class_def = ClassDefinition(
                                name=node.name,
                                line_number=node.lineno,
                                bases=bases,
                                methods=methods,
                                fields=fields,
                                type_hints={},
                            )
                            classes.append(class_def)

                        # Extract imports from code block
                        elif isinstance(node, ast.Import):
                            for alias in node.names:
                                imports.append(
                                    ImportStatement(
                                        module=alias.name,
                                        names=[
                                            alias.asname if alias.asname else alias.name
                                        ],
                                        line_number=node.lineno,
                                    )
                                )

                        elif isinstance(node, ast.ImportFrom):
                            module = node.module or ""
                            names = [alias.name for alias in node.names]
                            imports.append(
                                ImportStatement(
                                    module=module, names=names, line_number=node.lineno
                                )
                            )

                except SyntaxError:
                    # Skip code blocks that aren't valid Python
                    pass

            # Recursively process children of this element
            if hasattr(element, "children"):
                for child in element.children:  # type: ignore[attr-defined]
                    self._extract_from_element(
                        child, classes, imports, type_hints, code_blocks
                    )

        elif hasattr(element, "children"):
            for child in element.children:  # type: ignore[attr-defined]
                self._extract_from_element(
                    child, classes, imports, type_hints, code_blocks
                )

    def get_supported_extensions(self) -> list[str]:
        """Return supported file extensions."""
        return [".md"]


__all__ = [
    "BaseSpecParser",
    "ClassDefinition",
    "ImportStatement",
    "MarkdownSpecParser",
    "PythonSpecParser",
    "SpecExtraction",
    "SpecParser",
    "TypeHint",
]
