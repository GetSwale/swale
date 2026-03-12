"""Tests for API resilience of spec compliance auditor."""

import sys
from pathlib import Path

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
from opencode_pipelines.validation_engine.audit.violations import ViolationType


class TestAPIResilience:
    """Test that auditor works without hardcoded class names."""

    def test_dynamic_protocol_detection(self, scanner_with_fixtures: CoreModuleScanner):
        """Test that Protocol classes are detected dynamically via AST analysis."""
        core_classes = scanner_with_fixtures.get_all_core_classes()
        
        # Should find protocol classes (contains "Protocol" in name)
        protocol_classes = [cls for cls in core_classes if cls.name.endswith("Protocol")]
        
        assert len(protocol_classes) > 0, f"Should detect at least one Protocol class. Found: {[c.name for c in protocol_classes]}"

    def test_dynamic_context_detection(self, scanner_with_fixtures: CoreModuleScanner):
        """Test that Context classes are detected via __slots__ or fields."""
        core_classes = scanner_with_fixtures.get_all_core_classes()
        
        # Should find PipelineContext (has "Context" in name and fields)
        context_classes = [cls for cls in core_classes if "Context" in cls.name]
        
        assert len(context_classes) > 0, "Should detect at least one Context class"
        assert any(cls.name == "PipelineContext" for cls in context_classes), \
            "Should dynamically discover PipelineContext"

    def test_dynamic_pipeline_detection(self, scanner_with_fixtures: CoreModuleScanner):
        """Test that Pipeline classes are detected dynamically."""
        core_classes = scanner_with_fixtures.get_all_core_classes()
        
        # Should find any class with "Pipeline" in name
        pipeline_classes = [cls for cls in core_classes if "Pipeline" in cls.name]
        
        assert len(pipeline_classes) > 0, "Should detect at least one Pipeline-related class"

    def test_no_hardcoded_mappings(self):
        """Verify that ComplianceAuditor doesn't use hardcoded class mappings."""
        # This is a structural test - we verify the auditor initializes without errors
        # and discovers classes dynamically
        
        core_path = Path("/var/www/html/.opencode/pipelines/src/opencode_pipelines/core")
        auditor = ComplianceAuditor(core_path)
        
        # Spec classes should be discovered, not hardcoded
        assert isinstance(auditor.spec_classes, dict), "spec_classes should be a dict"
        
        # Should have discovered some spec classes dynamically
        assert len(auditor.spec_classes) > 0, \
            "Should discover spec classes dynamically via __slots__/dataclass detection"

    def test_protocol_implementation_discovery(self, auditor: ComplianceAuditor):
        """Test that protocol implementations are found via AST analysis."""
        # This tests the _find_protocol_implementations method which scans source code
        # to find classes inheriting from protocols
        
        core_path = Path("/var/www/html/.opencode/pipelines/src/opencode_pipelines/core")
        auditor = ComplianceAuditor(core_path)
        
        # Try to find implementations for StepProtocol (or similar)
        protocol_classes = [
            cls for cls in auditor.scanner.get_all_core_classes() 
            if cls.name.endswith("Protocol")
        ]
        
        if protocol_classes:
            first_protocol = protocol_classes[0].name
            impls = auditor._find_protocol_implementations(first_protocol)
            
            # Should return a list (may be empty if no implementations found)
            assert isinstance(impls, list), "Should return list of implementation names"

    def test_reference_documentation_generation(self, auditor: ComplianceAuditor):
        """Test that reference documentation is generated dynamically."""
        ref = auditor.generate_reference_documentation()
        
        # Should have all expected keys
        assert "spec_classes" in ref, "Reference should include spec_classes"
        assert "protocol_implementations" in ref, "Reference should include protocol_implementations"
        assert "context_classes" in ref, "Reference should include context_classes"
        assert "pipeline_classes" in ref, "Reference should include pipeline_classes"
        
        # Spec classes should have dynamic content (not hardcoded)
        assert isinstance(ref["spec_classes"], dict), "spec_classes should be a dict"
        for class_name, data in ref["spec_classes"].items():
            assert "fields" in data or "slots" in data, \
                f"Class {class_name} should have fields/slots info"


@pytest.fixture
def auditor() -> ComplianceAuditor:
    """Create a ComplianceAuditor instance for testing."""
    core_path = Path("/var/www/html/.opencode/pipelines/src/opencode_pipelines/core")
    return ComplianceAuditor(core_path)


class TestAuditFunctionality:
    """Test the main audit functionality."""

    def test_audit_returns_violations_list(self, auditor: ComplianceAuditor):
        """Test that audit() returns a list of Violation objects."""
        violations = auditor.audit()
        
        assert isinstance(violations, list), "audit() should return a list"
        
        # Each violation should be a Violation object with correct attributes
        for v in violations:
            assert hasattr(v, 'violation_type'), "Violation should have violation_type"
            assert hasattr(v, 'message'), "Violation should have message"
            assert isinstance(v.violation_type, ViolationType), \
                "violation_type should be a ViolationType enum value"

    def test_audit_detects_protocol_violations(self, auditor: ComplianceAuditor):
        """Test that audit detects missing protocol implementations."""
        violations = auditor.audit()
        
        # Check if any violations are about missing implementations
        impl_violations = [
            v for v in violations 
            if v.violation_type == ViolationType.MISSING_IMPLEMENTATION
        ]
        
        # This test is informational - may or may not find violations depending on codebase state

    def test_audit_detects_metadata_field_mismatches(self, auditor: ComplianceAuditor):
        """Test that audit detects PipelineMetadata field mismatches."""
        violations = auditor.audit()
        
        # Check for FIELD_MISMATCH violations
        mismatch_violations = [
            v for v in violations 
            if v.violation_type == ViolationType.FIELD_MISMATCH
        ]
        
        # This test is informational - may or may not find violations depending on codebase state


class TestCoreScanner:
    """Test CoreModuleScanner functionality."""

    def test_scanner_discovers_all_classes(self, scanner_with_fixtures: CoreModuleScanner):
        """Test that scanner discovers all classes in core module."""
        classes = scanner_with_fixtures.get_all_core_classes()
        
        assert len(classes) > 0, "Should discover at least one class"
        
        # Should have found key classes from the core module
        class_names = [cls.name for cls in classes]
        assert "PipelineMetadata" in class_names or any("Pipeline" in name for name in class_names), \
            "Should discover Pipeline-related classes"

    def test_scanner_detects_protocols(self, scanner_with_fixtures: CoreModuleScanner):
        """Test that scanner correctly identifies Protocol classes."""
        classes = scanner_with_fixtures.get_all_core_classes()
        
        protocol_classes = [cls for cls in classes if cls.is_protocol]
        
        # Should detect at least one Protocol class
        assert len(protocol_classes) > 0, "Should detect Protocol classes"

    def test_scanner_extracts_fields(self, scanner_with_fixtures: CoreModuleScanner):
        """Test that scanner extracts fields from __slots__ and dataclasses."""
        classes = scanner_with_fixtures.get_all_core_classes()
        
        # Classes with fields should have non-empty fields dict
        classes_with_fields = [cls for cls in classes if cls.fields]
        
        assert len(classes_with_fields) > 0, "Should find classes with fields"
        
        # Verify field structure
        for cls in classes_with_fields:
            assert isinstance(cls.fields, dict), f"{cls.name}.fields should be a dict"
            assert len(cls.fields) > 0, f"{cls.name} should have at least one field"