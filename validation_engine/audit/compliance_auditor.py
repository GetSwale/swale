"""Compliance Auditor - Main audit logic with API resilience."""

from __future__ import annotations

import ast
import inspect
import os
from pathlib import Path
from typing import Any, cast

import re as regex

from .core_scanner import CoreModuleScanner, CoreClassInfo
from .violations import (
    PATTERN_REINVENTION_PATTERNS,
    SpecClassReference,
    Violation,
    ViolationType,
)
from .violation_detectors import (
    ImportErrorDetector,
    EnhancedProtocolViolationDetector as ProtocolViolationDetector,
    ContextAttributeDetector,
    PatternReinventionDetector,
    SRPDetector,
    SimilarityMatchDetector,
)


class ComplianceAuditor:
    """API-resilient spec compliance auditor using dynamic AST analysis with joint detection."""

    def __init__(self, core_module_path: str | Path):
        self.core_module_path = Path(core_module_path)
        self.scanner = CoreModuleScanner(self.core_module_path)
        self.scanner.scan()  # Actually scan the module
        self.spec_classes: dict[str, SpecClassReference] = {}
        self._load_spec_classes()
        
        self.detectors: list[Any] = [
            ImportErrorDetector(self.scanner),
            SimilarityMatchDetector(self.scanner),
            ProtocolViolationDetector(self.scanner),
            ContextAttributeDetector(self.scanner),
            PatternReinventionDetector(),
            SRPDetector(self.scanner, method_threshold=5),
        ]

    def _load_spec_classes(self) -> None:
        """Dynamically discover spec classes from __slots__ and dataclasses."""
        module_source = self.scanner.get_module_source()
        if not module_source:
            return

        tree = ast.parse(module_source)
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                class_info = self._analyze_class_node(node)
                if class_info:
                    # Check if it has __slots__ or dataclass fields (spec classes)
                    if class_info.fields:
                        spec_ref = SpecClassReference(
                            class_name=class_info.name,
                            file_path=str(self.core_module_path),
                            line_number=class_info.line_number,
                            usage_context="spec_class",
                        )
                        self.spec_classes[class_info.name] = spec_ref

    def _analyze_class_node(self, node: ast.ClassDef) -> CoreClassInfo | None:
        """Analyze a class node to determine if it's a spec class."""
        # Check for __slots__ (most reliable indicator)
        slots_attr = self._find_slots_attribute(node)
        if slots_attr:
            return self.scanner.create_core_class_info_from_node(node, is_spec_class=True)

        # Fallback: check for dataclass decorator
        if self._is_dataclass(node):
            return self.scanner.create_core_class_info_from_node(node, is_spec_class=True)

        return None

    def _find_slots_attribute(self, node: ast.ClassDef) -> list[str] | None:
        """Find __slots__ attribute in class body."""
        for item in node.body:
            if isinstance(item, ast.Assign):
                for target in item.targets:
                    if isinstance(target, ast.Name) and target.id == "__slots__":
                        slots = self._extract_slots_from_value(item.value)
                        return slots if slots else None
        return None

    def _extract_slots_from_value(self, value: ast.expr) -> list[str] | None:
        """Extract slot names from __slots__ assignment."""
        if isinstance(value, ast.List):
            return [
                elt.value.strip('"').strip("'")
                for elt in value.elts
                if isinstance(elt, ast.Constant) and isinstance(elt.value, str)
            ]
        elif isinstance(value, ast.Tuple):
            return [
                elt.value.strip('"').strip("'")
                for elt in value.elts
                if isinstance(elt, ast.Constant) and isinstance(elt.value, str)
            ]
        return None

    def _is_dataclass(self, node: ast.ClassDef) -> bool:
        """Check if class is decorated with @dataclass."""
        for decorator in node.decorator_list:
            if isinstance(decorator, ast.Name) and decorator.id == "dataclass":
                return True
            elif (
                isinstance(decorator, ast.Call)
                and isinstance(decorator.func, ast.Name)
                and decorator.func.id == "dataclass"
            ):
                return True
        return False

    def audit(self) -> list[Violation]:
        """Run all compliance checks and return violations using shared detectors."""
        from .spec_parser import PythonSpecParser
        
        violations: list[Violation] = []

        # Use shared detector infrastructure for joint detection
        parser = PythonSpecParser()
        
        # Scan all Python files in the core module, excluding test files
        py_files = self._get_production_py_files()
        for py_file in py_files:
            try:
                extraction = parser.parse(py_file)
                for detector in self.detectors:
                    detector_violations = detector.detect(extraction)
                    violations.extend(detector_violations)
            except FileNotFoundError as e:
                import sys

                print(f"⚠️  File not found: {e}", file=sys.stderr)
            except SyntaxError as e:
                import sys

                print(f"⚠️  Syntax error in {py_file}: {e}", file=sys.stderr)
            except Exception as e:
                import sys

                import traceback

                print(
                    f"⚠️  Unexpected error parsing {py_file}: {e}",
                    file=sys.stderr,
                )
                print(traceback.format_exc(), file=sys.stderr)

        # Maintain backward compatibility with existing checks
        protocol_violations = self._check_protocol_implementations()
        violations.extend(protocol_violations)

        metadata_violations = self._check_pipeline_metadata_fields()
        violations.extend(metadata_violations)

        context_violations = self._check_context_attributes()
        violations.extend(context_violations)

        pipeline_violations = self._check_pipeline_class_structure()
        violations.extend(pipeline_violations)

        # Keep pattern reinvention detection (was _check_pattern_reinventions)
        pattern_violations = self._check_pattern_reinventions()
        violations.extend(pattern_violations)

        return violations

    def _check_protocol_implementations(self) -> list[Violation]:
        """Check that all Protocol classes have implementations."""
        violations = []
        core_classes = self.scanner.get_all_core_classes()

        # Find all Protocol classes dynamically (suffix pattern)
        protocol_classes = [
            cls for cls in core_classes if cls.name.endswith("Protocol")
        ]

        for protocol_cls in protocol_classes:
            # Look for implementations by scanning for attribute assignments
            impls = self._find_protocol_implementations(protocol_cls.name)
            if not impls:
                violations.append(
                    Violation(
                        violation_type=ViolationType.MISSING_IMPLEMENTATION,
                        message=f"Protocol '{protocol_cls.name}' has no implementations",
                        class_name=protocol_cls.name,
                        file_path=str(self.core_module_path),
                    )
                )

        return violations

    def _find_protocol_implementations(self, protocol_name: str) -> list[str]:
        """Find classes that implement a given Protocol via AST analysis."""
        module_source = self.scanner.get_module_source()
        if not module_source:
            return []

        tree = ast.parse(module_source)
        implementations = []

        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                # Check bases for Protocol inheritance
                for base in node.bases:
                    if isinstance(base, ast.Name) and base.id == protocol_name:
                        implementations.append(node.name)
                        break

                    # Check for qualified name (module.Protocol)
                    if isinstance(base, ast.Attribute):
                        if base.attr == protocol_name:
                            implementations.append(node.name)
                            break

        return implementations

    def _check_pipeline_metadata_fields(self) -> list[Violation]:
        """Check that Pipeline classes have correct metadata fields."""
        violations = []
        core_classes = self.scanner.get_all_core_classes()

        pipeline_classes = [cls for cls in core_classes if "Pipeline" in cls.name]
        metadata_class = next(
            (cls for cls in core_classes if cls.name == "PipelineMetadata"), None
        )

        if not metadata_class or not metadata_class.fields:
            return violations

        expected_fields = set(metadata_class.fields.keys())

        for pipeline_cls in pipeline_classes:
            # Get actual fields from class definition
            actual_fields = self._get_class_fields(pipeline_cls.name)
            missing_fields = expected_fields - set(actual_fields.keys())

            if missing_fields:
                violations.append(
                    Violation(
                        violation_type=ViolationType.FIELD_MISMATCH,
                        message=f"Pipeline '{pipeline_cls.name}' missing metadata fields: {missing_fields}",
                        class_name=pipeline_cls.name,
                        file_path=str(self.core_module_path),
                    )
                )

        return violations

    def _get_class_fields(self, class_name: str) -> dict[str, str]:
        """Get field names from a class definition."""
        module_source = self.scanner.get_module_source()
        if not module_source:
            return {}

        tree = ast.parse(module_source)
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef) and node.name == class_name:
                fields: dict[str, str] = {}
                for item in node.body:
                    if isinstance(item, ast.AnnAssign):
                        if isinstance(item.target, ast.Name):
                            field_type = "Any"
                            if item.annotation:
                                field_type = self.scanner._extract_annotation_str(item.annotation)
                            fields[item.target.id] = field_type
                return fields
        return {}

    def _check_context_attributes(self) -> list[Violation]:
        """Check that context attributes are used correctly."""
        violations = []
        core_classes = self.scanner.get_all_core_classes()

        # Find context-like classes (suffix pattern or __slots__ detection)
        context_classes = [cls for cls in core_classes if "Context" in cls.name]

        for context_cls in context_classes:
            # Verify context attributes match expected patterns
            ctx_fields = self._get_class_fields(context_cls.name)
            if not ctx_fields:
                continue

            # Check for common context attribute violations
            # Context classes should have 'metadata' field if they're meant to hold metadata
            if "metadata" not in ctx_fields and any("meta" in attr.lower() for attr in ctx_fields):
                meta_attrs = [attr for attr in ctx_fields if "meta" in attr.lower()]
                violations.append(
                    Violation(
                        violation_type=ViolationType.CONTEXT_VIOLATION,
                        message=f"Context '{context_cls.name}' has metadata-like attributes ({meta_attrs}) but no 'metadata' field",
                        class_name=context_cls.name,
                        file_path=str(self.core_module_path),
                        severity="MEDIUM",
                    )
                )

            # Check for missing common context fields in non-test contexts
            if not context_cls.name.startswith("Test") and "state" not in ctx_fields:
                violations.append(
                    Violation(
                        violation_type=ViolationType.CONTEXT_VIOLATION,
                        message=f"Context '{context_cls.name}' missing expected 'state' field",
                        class_name=context_cls.name,
                        file_path=str(self.core_module_path),
                        severity="LOW",
                    )
                )

        return violations

    def _check_pattern_reinventions(self) -> list[Violation]:
        """Detect pattern reinvention (DRY/SOLID violations)."""
        from .spec_parser import PythonSpecParser
        
        violations: list[Violation] = []
        
        # Use production files only, excluding test files
        py_files = self._get_production_py_files()
        file_contents: dict[str, str] = {}
        for pf in py_files:
            try:
                file_contents[str(pf)] = pf.read_text()
            except FileNotFoundError as e:
                import sys

                print(f"⚠️  File not found: {e}", file=sys.stderr)
            except PermissionError as e:
                import sys

                print(
                    f"⚠️  Permission denied reading {pf}: {e}",
                    file=sys.stderr,
                )
            except Exception as e:
                import sys

                import traceback

                print(
                    f"⚠️  Unexpected error reading {pf}: {e}",
                    file=sys.stderr,
                )
                print(traceback.format_exc(), file=sys.stderr)

        for file_path_str, source in file_contents.items():
            for pattern_info in PATTERN_REINVENTION_PATTERNS:
                pattern_name = pattern_info["name"]
                regex_pattern = pattern_info["regex"]
                severity = pattern_info["severity"]
                core_alternative = pattern_info["core_alternative"]

                matches = list(regex.finditer(regex_pattern, source))
                if matches:
                    # Count occurrences per file
                    violation_count = len(matches)
                    violations.append(
                        Violation(
                            violation_type=ViolationType.PATTERN_REINVENTION,
                            message=f"{pattern_name} ({violation_count} occurrence(s)): {core_alternative}",
                            class_name=None,
                            file_path=file_path_str,
                            severity=severity,
                        )
                    )

        return violations

    def _check_pipeline_class_structure(self) -> list[Violation]:
        """Check Pipeline class structure compliance."""
        violations = []
        core_classes = self.scanner.get_all_core_classes()

        pipeline_classes = [cls for cls in core_classes if "Pipeline" in cls.name]

        for pipeline_cls in pipeline_classes:
            # Skip Mock and Test pipelines - they're test fixtures
            if any(pattern in pipeline_cls.name for pattern in ["Mock", "Test"]):
                continue

            # Check that pipeline classes have required methods
            methods = self._get_class_methods(pipeline_cls.name)

            # 'run' method is essential for production pipelines
            if "run" not in methods:
                violations.append(
                    Violation(
                        violation_type=ViolationType.MISSING_METHOD,
                        message=f"Pipeline '{pipeline_cls.name}' missing required 'run' method",
                        class_name=pipeline_cls.name,
                        file_path=str(self.core_module_path),
                    )
                )

        return violations

    def _get_production_py_files(self) -> list[Path]:
        """Get production Python files, excluding test files."""
        all_py_files = list(self.core_module_path.rglob("*.py"))

        # Define exclusion patterns for test files
        test_patterns = [
            "test_",  # test_*.py
            "_test.py",  # *_test.py
            "conftest",  # conftest.py
            "Mock",  # Mock*.py
            "TestPipeline",  # TestPipeline*.py
            "/tests/",  # files in tests/ directory
            "__pycache__",  # cache directories
        ]

        production_files: list[Path] = []
        for py_file in all_py_files:
            filename = py_file.name.lower()
            filepath = str(py_file).lower()

            is_test_file = any(
                pattern in filename or pattern in filepath for pattern in test_patterns
            )

            if not is_test_file:
                production_files.append(py_file)

        return production_files

    def _get_class_methods(self, class_name: str) -> list[str]:
        """Get method names from a class definition."""
        module_source = self.scanner.get_module_source()
        if not module_source:
            return []

        tree = ast.parse(module_source)
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef) and node.name == class_name:
                methods = []
                for item in node.body:
                    if isinstance(item, ast.FunctionDef):
                        if not item.name.startswith("_"):  # Exclude private methods
                            methods.append(item.name)
                return methods
        return []

    def generate_reference_documentation(self) -> dict[str, Any]:
        """Generate structured reference documentation for agents."""
        core_classes = self.scanner.get_all_core_classes()

        reference = {
            "spec_classes": {},
            "protocol_implementations": {},
            "context_classes": [],
            "pipeline_classes": [],
        }

        # Categorize classes (check Protocol first to avoid misclassification)
        for cls in core_classes:
            if cls.name.endswith("Protocol"):  # Protocols are special - check first
                implementations = self._find_protocol_implementations(cls.name)
                reference["protocol_implementations"][cls.name] = {
                    "has_fields": bool(cls.fields),
                    "fields": list(cls.fields.keys()) if cls.fields else [],
                    "implementations": implementations,
                }
            elif cls.fields:  # Spec classes have fields (from __slots__ or dataclass)
                reference["spec_classes"][cls.name] = {
                    "fields": list(cls.fields.keys()),
                    "purpose": cls.purpose,
                }
            elif "Context" in cls.name:
                reference["context_classes"].append(
                    {
                        "name": cls.name,
                        "fields": list(cls.fields.keys()),
                        "purpose": cls.purpose,
                    }
                )
            elif "Pipeline" in cls.name:
                methods = self._get_class_methods(cls.name)
                reference["pipeline_classes"].append(
                    {"name": cls.name, "methods": methods}
                )

        return reference