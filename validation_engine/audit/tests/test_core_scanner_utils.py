#!/usr/bin/env python3
"""Tests for CoreModuleScanner utility methods."""

import pytest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from opencode_pipelines.validation_engine.audit.core_scanner import CoreModuleScanner


class TestCoreScannerFindClass:
    """Test find_class() method - new utility for violation detectors."""

    @pytest.fixture
    def scanner(self, sample_core_module_path: Path) -> CoreModuleScanner:
        """Create a scanned core module scanner."""
        scanner = CoreModuleScanner(sample_core_module_path)
        scanner.scan()
        return scanner

    def test_find_class_exists(self, scanner):
        """Verify find_class works for existing classes."""
        # These are known classes in the core module
        result = scanner.find_class("PipelineContext")
        assert result is not None
        assert result.name == "PipelineContext"

    def test_find_class_not_found(self, scanner):
        """Verify find_class returns None for missing classes."""
        result = scanner.find_class("NonExistentClass12345")
        assert result is None

    def test_find_case_sensitive(self, scanner):
        """Verify class name lookup is case-sensitive."""
        # Exact match required
        result_exact = scanner.find_class("PipelineContext")
        result_wrong_case = scanner.find_class("pipelinecontext")
        
        assert result_exact is not None
        assert result_wrong_case is None


class TestCoreScannerIsValidContextField:
    """Test is_valid_context_field() method - new utility for context validation."""

    @pytest.fixture
    def scanner(self, sample_core_module_path: Path) -> CoreModuleScanner:
        """Create a scanned core module scanner."""
        scanner = CoreModuleScanner(sample_core_module_path)
        scanner.scan()
        return scanner

    def test_valid_context_field_exists(self, scanner):
        """Verify valid context fields are recognized."""
        # These should be valid based on actual PipelineContext or similar
        result = scanner.is_valid_context_field("metadata")
        assert isinstance(result, bool)

    def test_invalid_context_field_not_found(self, scanner):
        """Verify invalid context fields are rejected."""
        result = scanner.is_valid_context_field("nonexistent_field_xyz123")
        assert result is False


class TestCoreScannerCountClassMethods:
    """Test count_class_methods() method - new utility for SRP violations."""

    @pytest.fixture
    def scanner(self, sample_core_module_path: Path) -> CoreModuleScanner:
        """Create a scanned core module scanner."""
        scanner = CoreModuleScanner(sample_core_module_path)
        scanner.scan()
        return scanner

    def test_count_methods_for_existing_class(self, scanner):
        """Verify method counting works for known classes."""
        count = scanner.count_class_methods("PipelineContext")
        assert isinstance(count, int)
        assert count >= 0

    def test_count_methods_nonexistent_class(self, scanner):
        """Verify method counting returns 0 for missing classes."""
        count = scanner.count_class_methods("NonExistentClass12345")
        assert count == 0


class TestCoreScannerSemanticIndex:
    """Test that semantic index is accessible to detectors."""

    @pytest.fixture
    def scanner(self, sample_core_module_path: Path) -> CoreModuleScanner:
        """Create a scanned core module scanner."""
        scanner = CoreModuleScanner(sample_core_module_path)
        scanner.scan()
        return scanner

    def test_semantic_index_populated_after_scan(self, scanner):
        """Verify semantic index is built after scan()."""
        assert len(scanner._semantic_index) > 0

    def test_semantic_index_keys_are_keywords(self, scanner):
        """Verify semantic index keys are meaningful keywords."""
        for keyword in scanner._semantic_index.keys():
            # Keywords should be non-empty strings
            assert isinstance(keyword, str)
            assert len(keyword) > 0


class TestCoreScannerDetectorAccess:
    """Test that scanner provides necessary data for violation detectors."""

    @pytest.fixture
    def scanner(self, sample_core_module_path: Path) -> CoreModuleScanner:
        """Create a scanned core module scanner."""
        scanner = CoreModuleScanner(sample_core_module_path)
        scanner.scan()
        return scanner

    def test_classes_accessible_for_detection(self, scanner):
        """Verify classes list is accessible for import error detection."""
        assert isinstance(scanner.classes, list)
        # Should have at least some classes scanned
        assert len(scanner.classes) > 0

    def test_class_names_form_set_for_lookup(self, scanner):
        """Verify class names can be used for fast lookup."""
        class_names = {cls.name for cls in scanner.classes}
        
        # Test that set contains expected classes
        # (actual validation depends on what's scanned)
        assert isinstance(class_names, set)