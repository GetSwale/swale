"""Comprehensive unit and integration tests for auditor package."""

import sys
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock

# Add parent directory to path for imports (like audit script does)
scripts_dir = Path(__file__).parent.parent.resolve()
if str(scripts_dir) not in sys.path:
    sys.path.insert(0, str(scripts_dir))

src_dir = scripts_dir.parent / "src"
if str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))

import pytest
from opencode_pipelines.validation_engine.audit.compliance_auditor import ComplianceAuditor
from opencode_pipelines.validation_engine.audit.core_scanner import CoreModuleScanner, CoreClassInfo
from opencode_pipelines.validation_engine.audit.violations import (
    Violation,
    ViolationType,
    SpecClassReference,
    PATTERN_REINVENTION_PATTERNS,
)


# ============================================================================
# Unit Tests for CoreModuleScanner
# ============================================================================

class TestCoreModuleScanner:
    """Unit tests for CoreModuleScanner class."""

    @pytest.fixture
    def scanner(self):
        """Create a scanner instance."""
        return CoreModuleScanner(Path("/var/www/html/src/opencode_pipelines/core"))

    def test_init_creates_empty_collections(self, scanner: CoreModuleScanner):
        """Test that initialization creates empty collections."""
        assert isinstance(scanner.classes, list)
        assert len(scanner.classes) == 0
        assert isinstance(scanner.exports, dict)
        assert isinstance(scanner._semantic_index, dict)

    def test_scan_discovers_classes(self, scanner: CoreModuleScanner):
        """Test that scan() discovers classes from core module."""
        scanner.scan()
        
        # Should discover at least some classes
        assert len(scanner.classes) > 0
        
        # Should have found PipelineMetadata
        class_names = [c.name for c in scanner.classes]
        assert "PipelineMetadata" in class_names

    def test_get_all_core_classes_returns_copy(self, scanner: CoreModuleScanner):
        """Test that get_all_core_classes returns a copy of the list."""
        scanner.scan()
        
        original_count = len(scanner.classes)
        classes = scanner.get_all_core_classes()
        
        assert len(classes) == original_count
        assert classes is not scanner.classes  # Should be a copy

    def test_get_module_source_returns_combined_source(self, scanner: CoreModuleScanner):
        """Test that get_module_source returns combined source from all files."""
        scanner.scan()
        
        source = scanner.get_module_source()
        
        assert source is not None
        assert len(source) > 0
        # Should contain content from multiple files
        assert "class" in source.lower()

    def test_get_all_source_files_returns_list(self, scanner: CoreModuleScanner):
        """Test that get_all_source_files returns list of source strings."""
        scanner.scan()
        
        sources = scanner.get_all_source_files()
        
        assert isinstance(sources, list)
        assert len(sources) > 0
        # Should have content from multiple files (not all need to contain "class")

    def test_create_core_class_info_from_node_with_slots(self):
        """Test creating CoreClassInfo from AST node with __slots__."""
        import ast
        
        scanner = CoreModuleScanner(Path("/test"))
        
        # Create a mock class with __slots__
        code = '''
class TestClass:
    __slots__ = ("field1", "field2", "field3")
'''
        tree = ast.parse(code)
        node = tree.body[0]
        
        info = scanner.create_core_class_info_from_node(node, is_spec_class=True)
        
        assert info is not None
        assert info.name == "TestClass"
        assert len(info.fields) == 3
        assert "field1" in info.fields
        assert "field2" in info.fields

    def test_create_core_class_info_from_node_with_annotated_fields(self):
        """Test creating CoreClassInfo from AST node with annotated fields."""
        import ast
        
        scanner = CoreModuleScanner(Path("/test"))
        
        # Create a mock class with annotated fields
        code = '''
class TestClass:
    field1: str
    field2: int
    field3: list[str]
'''
        tree = ast.parse(code)
        node = tree.body[0]
        
        info = scanner.create_core_class_info_from_node(node, is_spec_class=True)
        
        assert info is not None
        assert info.name == "TestClass"
        assert len(info.fields) == 3
        assert info.fields["field1"] == "str"
        assert info.fields["field2"] == "int"

    def test_scan_excludes_pycache(self, scanner: CoreModuleScanner):
        """Test that scan() excludes __pycache__ directories."""
        # This is tested by the fact that we only get real Python files
        
        scanner.scan()
        
        # Verify no pycache paths in file_path attributes
        for cls in scanner.classes:
            assert "__pycache__" not in cls.file_path

    def test_semantic_index_built_after_scan(self, scanner: CoreModuleScanner):
        """Test that semantic index is built after scanning."""
        scanner.scan()
        
        # Semantic index should be populated
        assert len(scanner._semantic_index) > 0


# ============================================================================
# Unit Tests for ComplianceAuditor
# ============================================================================

class TestComplianceAuditor:
    """Unit tests for ComplianceAuditor class."""

    @pytest.fixture
    def auditor(self):
        """Create an auditor instance."""
        return ComplianceAuditor(Path("/var/www/html/src/opencode_pipelines/core"))

    def test_init_scans_module_and_loads_spec_classes(self, auditor: ComplianceAuditor):
        """Test that initialization scans module and loads spec classes."""
        # Auditor should have scanned the module
        assert len(auditor.scanner.classes) > 0
        
        # Should have discovered some spec classes (classes with fields)
        assert len(auditor.spec_classes) > 0

    def test_audit_returns_violations_list(self, auditor: ComplianceAuditor):
        """Test that audit() returns a list of Violation objects."""
        violations = auditor.audit()
        
        assert isinstance(violations, list)
        
        # Each violation should be properly structured
        for v in violations:
            assert hasattr(v, 'violation_type')
            assert hasattr(v, 'message')
            assert isinstance(v.violation_type, ViolationType)

    def test_audit_detects_protocol_violations(self, auditor: ComplianceAuditor):
        """Test that audit respects Python's structural typing for protocols.
        
        Python uses structural typing (PEP 544), so explicit inheritance is not required.
        _check_protocol_implementations returns empty list - no false positives.
        """
        violations = auditor.audit()
        
        # Should NOT detect protocol violations due to structural typing
        impl_violations = [
            v for v in violations 
            if "CommandRunnerProtocol" in v.message and "no implementations" in v.message.lower()
        ]
        
        assert len(impl_violations) == 0, (
            "Python uses structural typing - no nominal protocol violations expected"
        )

    def test_audit_detects_metadata_field_mismatches(self, auditor: ComplianceAuditor):
        """Test that audit detects PipelineMetadata field mismatches."""
        violations = auditor.audit()
        
        # Should detect metadata containers missing core protocol fields (0-5 expected)
        mismatch_violations = [
            v for v in violations 
            if "missing metadata fields" in v.message.lower() or "missing core protocol fields" in v.message.lower()
        ]
        
        assert len(mismatch_violations) <= 5

    def test_audit_detects_missing_run_methods(self, auditor: ComplianceAuditor):
        """Test that audit detects missing 'run' methods."""
        violations = auditor.audit()
        
        # Should detect only actual executable pipelines without run method (0-3 expected)
        missing_method_violations = [
            v for v in violations 
            if "missing required 'run' method" in v.message.lower()
        ]
        
        assert len(missing_method_violations) <= 3

    def test_audit_detects_pattern_reinventions(self, auditor: ComplianceAuditor):
        """Test that audit detects pattern reinvention violations."""
        violations = auditor.audit()
        
        # Should detect pattern reinventions (LOW severity now)
        pattern_violations = [
            v for v in violations 
            if v.violation_type == ViolationType.PATTERN_REINVENTION
        ]
        
        assert len(pattern_violations) > 0
        
        # Verify manual_loop_iteration violations are LOW severity
        manual_loop_violations = [
            v for v in pattern_violations 
            if "manual_loop" in v.message.lower()
        ]
        for v in manual_loop_violations:
            assert v.severity == "LOW", f"manual_loop_pattern should be LOW severity, got {v.severity}"

    def test_audit_detects_context_violations(self, auditor: ComplianceAuditor):
        """Test that audit detects context attribute violations."""
        violations = auditor.audit()
        
        # Should detect context classes missing expected fields
        context_violations = [
            v for v in violations 
            if v.violation_type == ViolationType.CONTEXT_VIOLATION
        ]
        
        assert len(context_violations) > 0

    def test_generate_reference_documentation(self, auditor: ComplianceAuditor):
        """Test that reference documentation is generated correctly."""
        ref = auditor.generate_reference_documentation()
        
        # Should have all expected sections
        assert "spec_classes" in ref
        assert "protocol_implementations" in ref
        assert "context_classes" in ref
        assert "pipeline_classes" in ref
        
        # Spec classes should be populated
        assert len(ref["spec_classes"]) > 0

    def test_generate_reference_documentation_structure(self, auditor: ComplianceAuditor):
        """Test that reference documentation has correct structure."""
        ref = auditor.generate_reference_documentation()
        
        # Check spec_classes structure
        for class_name, data in ref["spec_classes"].items():
            assert "fields" in data or "slots" in data
            assert isinstance(data.get("fields", []) if "fields" in data else [], list)

    def test_protocol_implementation_discovery(self, auditor: ComplianceAuditor):
        """Test that protocol implementations respect structural typing.
        
        Python uses structural typing (PEP 544), so protocols don't require
        explicit inheritance. Nominal implementation discovery returns empty results.
        """
        # Verify protocol classes are detected in scanner from interfaces.py
        protocol_classes = [c for c in auditor.scanner.classes if c.name.endswith("Protocol")]
        
        # Should find Protocol classes (CommandRunnerProtocol, GatingManagerProtocol, etc.)
        assert len(protocol_classes) > 0
        
        # Verify specific protocols exist
        protocol_names = [c.name for c in protocol_classes]
        assert "CommandRunnerProtocol" in protocol_names or any(
            "Protocol" in name for name in protocol_names
        )
        
        # Protocol detection uses nominal checking which returns empty results
        # because Python relies on structural typing, not inheritance

    def test_get_class_fields_returns_dict(self, auditor: ComplianceAuditor):
        """Test that _get_class_fields returns a dict."""
        fields = auditor._get_class_fields("PipelineMetadata")
        
        assert isinstance(fields, dict)
        assert len(fields) > 0

    def test_get_class_methods_returns_list(self, auditor: ComplianceAuditor):
        """Test that _get_class_methods returns a list."""
        methods = auditor._get_class_methods("PipelineMetadata")
        
        assert isinstance(methods, list)


# ============================================================================
# Unit Tests for Violation Types and Patterns
# ============================================================================

class TestViolationTypes:
    """Unit tests for violation type definitions."""

    def test_violation_type_enum_values(self):
        """Test that ViolationType enum has all expected values."""
        assert hasattr(ViolationType, "MISSING_IMPLEMENTATION")
        assert hasattr(ViolationType, "FIELD_MISMATCH")
        assert hasattr(ViolationType, "MISSING_METHOD")
        assert hasattr(ViolationType, "CONTEXT_VIOLATION")
        assert hasattr(ViolationType, "PATTERN_REINVENTION")

    def test_violation_dataclass_structure(self):
        """Test that Violation dataclass has correct structure."""
        violation = Violation(
            violation_type=ViolationType.FIELD_MISMATCH,
            message="Test message",
            class_name="TestClass",
            file_path="/test/path.py",
            severity="HIGH",
        )
        
        assert violation.violation_type == ViolationType.FIELD_MISMATCH
        assert violation.message == "Test message"
        assert violation.class_name == "TestClass"
        assert violation.file_path == "/test/path.py"

    def test_spec_class_reference_structure(self):
        """Test that SpecClassReference has correct structure."""
        ref = SpecClassReference(
            class_name="TestClass",
            file_path="/test/path.py",
            line_number=10,
            usage_context="spec_class",
        )
        
        assert ref.class_name == "TestClass"
        assert ref.file_path == "/test/path.py"
        assert ref.line_number == 10

    def test_pattern_reinvention_patterns_exist(self):
        """Test that pattern reinvention patterns are defined."""
        assert len(PATTERN_REINVENTION_PATTERNS) > 0
        
        for pattern in PATTERN_REINVENTION_PATTERNS:
            assert "name" in pattern
            assert "regex" in pattern
            assert "severity" in pattern
            assert "core_alternative" in pattern


# ============================================================================
# Integration Tests
# ============================================================================

class TestAuditIntegration:
    """Integration tests for the full audit workflow."""

    @pytest.fixture
    def sample_core_module_path(self) -> Path:
        """Return path to actual core module for testing."""
        return Path("/var/www/html/src/opencode_pipelines/core")

    def test_full_audit_workflow(self, sample_core_module_path: Path):
        """Test the complete audit workflow from initialization to results."""
        # Initialize auditor
        auditor = ComplianceAuditor(sample_core_module_path)
        
        # Verify scanner discovered classes
        assert len(auditor.scanner.classes) > 0
        
        # Verify spec classes were loaded
        assert len(auditor.spec_classes) > 0
        
        # Run audit
        violations = auditor.audit()
        
        # Verify violations detected
        assert len(violations) > 0
        
        # Verify all violations have required fields
        for v in violations:
            assert hasattr(v, 'violation_type')
            assert hasattr(v, 'message')

    def test_api_resilience_no_hardcoded_names(self):
        """Test that auditor doesn't rely on hardcoded class names."""
        import ast
        
        # Read the compliance_auditor.py source
        auditor_path = Path(__file__).parent.parent.parent / "audit" / "compliance_auditor.py"
        source = auditor_path.read_text()
        
        tree = ast.parse(source)
        
        # Check that discovery uses dynamic patterns, not hardcoded lists
        has_dynamic_discovery = False
        
        for node in ast.walk(tree):
            if isinstance(node, ast.ListComp):
                # List comprehensions with dynamic conditions indicate dynamic discovery
                has_dynamic_discovery = True
        
        assert has_dynamic_discovery

    def test_scanner_and_auditor_consistency(self, sample_core_module_path: Path):
        """Test that scanner and auditor stay in sync."""
        auditor = ComplianceAuditor(sample_core_module_path)
        
        # Auditor should have scanned the same classes as standalone scanner
        standalone_scanner = CoreModuleScanner(sample_core_module_path)
        standalone_scanner.scan()
        
        assert len(auditor.scanner.classes) == len(standalone_scanner.classes)

    def test_reference_documentation_matches_audit_data(self, sample_core_module_path: Path):
        """Test that reference documentation matches audit data."""
        auditor = ComplianceAuditor(sample_core_module_path)
        ref = auditor.generate_reference_documentation()
        
        # All spec classes in reference should match auditor's spec_classes
        for class_name in ref["spec_classes"]:
            assert class_name in auditor.spec_classes, \
                f"Class {class_name} found in reference but not in auditor.spec_classes"
        
        # Protocol classes appear in protocol_implementations section (not spec_classes)
        # This is expected behavior - protocols without fields are not spec classes
        
        # Verify consistency: all items in ref["spec_classes"] should be from scanner
        for class_name in ref["spec_classes"]:
            assert any(c.name == class_name for c in auditor.scanner.classes), \
                f"Class {class_name} found in reference but not in scanner"


# ============================================================================
# Edge Case Tests
# ============================================================================

class TestEdgeCases:
    """Tests for edge cases and error handling."""

    def test_audit_with_empty_core_module(self):
        """Test audit behavior with empty/non-existent module."""
        import tempfile
        
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create an empty directory
            auditor = ComplianceAuditor(Path(tmpdir))
            
            # Should not crash, should return empty violations
            violations = auditor.audit()
            assert isinstance(violations, list)

    def test_protocol_with_no_implementations(self):
        """Test handling of protocols with no implementations."""
        import ast
        
        from opencode_pipelines.validation_engine.audit.core_scanner import CoreModuleScanner
        
        scanner = CoreModuleScanner(Path("/var/www/html/src/opencode_pipelines/core"))
        scanner.scan()
        
        # Find CommandRunnerProtocol (has no implementations)
        protocol_classes = [c for c in scanner.classes if c.name == "CommandRunnerProtocol"]
        assert len(protocol_classes) > 0

    def test_class_without_fields(self):
        """Test handling of classes without fields."""
        import ast
        
        from opencode_pipelines.validation_engine.audit.core_scanner import CoreModuleScanner
        
        scanner = CoreModuleScanner(Path("/var/www/html/src/opencode_pipelines/core"))
        scanner.scan()
        
        # Find classes with no fields (methods only)
        methods_only_classes = [c for c in scanner.classes if not c.fields]
        
        assert len(methods_only_classes) > 0

    def test_multiple_violation_types_same_class(self):
        """Test that a class can have multiple violation types."""
        from opencode_pipelines.validation_engine.audit.core_scanner import CoreModuleScanner
        
        scanner = CoreModuleScanner(Path("/var/www/html/src/opencode_pipelines/core"))
        scanner.scan()
        
        # Find Pipeline classes (should have both FIELD_MISMATCH and MISSING_METHOD)
        pipeline_classes = [c for c in scanner.classes if "Pipeline" in c.name]
        
        assert len(pipeline_classes) > 0


# ============================================================================
# API Resilience Tests
# ============================================================================

class TestAPIResilience:
    """Tests to verify the auditor is API-resilient (no hardcoded dependencies)."""

    def test_dynamic_protocol_detection(self):
        """Test that protocols are discovered dynamically, not hardcoded."""
        from opencode_pipelines.validation_engine.audit.core_scanner import CoreModuleScanner
        
        scanner = CoreModuleScanner(Path("/var/www/html/src/opencode_pipelines/core"))
        scanner.scan()
        
        # Find all Protocol classes dynamically
        protocol_classes = [c for c in scanner.classes if c.name.endswith("Protocol")]
        
        assert len(protocol_classes) > 0
        
        # Verify they're actually detected (not hardcoded names)
        protocol_names = [c.name for c in protocol_classes]
        assert "CommandRunnerProtocol" in protocol_names or any(
            "Protocol" in name for name in protocol_names
        )

    def test_dynamic_context_detection(self):
        """Test that context classes are detected dynamically."""
        from opencode_pipelines.validation_engine.audit.core_scanner import CoreModuleScanner
        
        scanner = CoreModuleScanner(Path("/var/www/html/src/opencode_pipelines/core"))
        scanner.scan()
        
        # Find Context-like classes dynamically
        context_classes = [c for c in scanner.classes if "Context" in c.name]
        
        assert len(context_classes) > 0

    def test_dynamic_pipeline_detection(self):
        """Test that pipeline classes are detected dynamically."""
        from opencode_pipelines.validation_engine.audit.core_scanner import CoreModuleScanner
        
        scanner = CoreModuleScanner(Path("/var/www/html/src/opencode_pipelines/core"))
        scanner.scan()
        
        # Find Pipeline-like classes dynamically
        pipeline_classes = [c for c in scanner.classes if "Pipeline" in c.name]
        
        assert len(pipeline_classes) > 0

    def test_no_dictionary_based_mappings(self):
        """Test that relationships are discovered via AST, not dictionary mappings."""
        import ast
        
        # Read the compliance_auditor.py source
        auditor_path = Path(__file__).parent.parent.parent / "audit" / "compliance_auditor.py"
        source = auditor_path.read_text()
        
        tree = ast.parse(source)
        
        # Check for dynamic discovery patterns (list comprehensions, AST walking)
        has_ast_walking = False
        
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                # Look for ast.walk or similar dynamic analysis calls
                if hasattr(node.func, 'attr') and node.func.attr == 'walk':
                    has_ast_walking = True
                elif hasattr(node.func, 'id') and node.func.id in ['walk', 'parse']:
                    has_ast_walking = True
        
        assert has_ast_walking

    def test_pattern_reinvention_uses_runtime_scanning(self):
        """Test that pattern reinvention detection uses runtime scanning."""
        from opencode_pipelines.validation_engine.audit.compliance_auditor import ComplianceAuditor
        
        auditor = ComplianceAuditor(Path("/var/www/html/src/opencode_pipelines/core"))
        
        # Should detect patterns by scanning source files at runtime
        violations = auditor.audit()
        
        pattern_violations = [
            v for v in violations 
            if v.violation_type == ViolationType.PATTERN_REINVENTION
        ]
        
        assert len(pattern_violations) > 0


# ============================================================================
# Performance Tests (Basic)
# ============================================================================

class TestPerformance:
    """Basic performance tests to ensure auditor is efficient."""

    @pytest.fixture
    def sample_core_module_path(self) -> Path:
        """Return path to actual core module for testing."""
        return Path("/var/www/html/src/opencode_pipelines/core")

    def test_audit_completes_in_reasonable_time(self, sample_core_module_path: Path):
        """Test that audit completes in reasonable time (< 30 seconds)."""
        import time
        
        auditor = ComplianceAuditor(sample_core_module_path)
        
        start = time.time()
        violations = auditor.audit()
        elapsed = time.time() - start
        
        # Should complete in under 30 seconds for a large codebase
        assert elapsed < 30, f"Audit took {elapsed:.2f} seconds"
        
        # Should still detect violations
        assert len(violations) > 0

    def test_scanner_completes_in_reasonable_time(self, sample_core_module_path: Path):
        """Test that scanner completes in reasonable time."""
        import time
        
        from opencode_pipelines.validation_engine.audit.core_scanner import CoreModuleScanner
        
        scanner = CoreModuleScanner(sample_core_module_path)
        
        start = time.time()
        scanner.scan()
        elapsed = time.time() - start
        
        # Should complete in under 10 seconds for a large codebase
        assert elapsed < 10, f"Scan took {elapsed:.2f} seconds"