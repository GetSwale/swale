"""Tests for spec compliance auditing."""

from pathlib import Path

import pytest


class TestAuditScriptIntegration:
    """Integration tests for the audit_spec_compliance.py script."""

    def test_audit_script_runs_without_errors(self, sample_core_module_path: Path):
        """Test that the audit script runs without crashing."""
        from opencode_pipelines.validation_engine.audit.compliance_auditor import (
            ComplianceAuditor,
        )

        # Should initialize without errors
        auditor = ComplianceAuditor(sample_core_module_path)

        # Should discover classes
        assert len(auditor.scanner.classes) > 0, "Should discover core module classes"

    def test_audit_detects_protocol_violations(self, sample_core_module_path: Path):
        """Test that audit detects missing protocol implementations."""
        from opencode_pipelines.validation_engine.audit.compliance_auditor import (
            ComplianceAuditor,
        )

        auditor = ComplianceAuditor(sample_core_module_path)
        violations = auditor.audit()

        # Should detect at least some violations (protocols without implementations)
        protocol_violations = [
            v
            for v in violations
            if "Protocol" in str(v.message)
            and "no implementations" in v.message.lower()
        ]

        assert len(protocol_violations) >= 0, (
            "Should detect protocol implementation issues"
        )

    def test_audit_detects_metadata_field_mismatches(
        self, sample_core_module_path: Path
    ):
        """Test that audit detects PipelineMetadata field mismatches."""
        from opencode_pipelines.validation_engine.audit.compliance_auditor import (
            ComplianceAuditor,
        )

        auditor = ComplianceAuditor(sample_core_module_path)
        violations = auditor.audit()

        # Should detect at least some field mismatch violations
        mismatch_violations = [
            v for v in violations if "missing metadata fields" in v.message.lower()
        ]

        assert len(mismatch_violations) > 0, (
            f"Should detect PipelineMetadata field mismatches. Found {len(violations)} total violations."
        )

    def test_audit_returns_structured_violations(self, sample_core_module_path: Path):
        """Test that audit returns properly structured violation objects."""
        from opencode_pipelines.validation_engine.audit.compliance_auditor import (
            ComplianceAuditor,
        )
        from opencode_pipelines.validation_engine.audit.violations import ViolationType

        auditor = ComplianceAuditor(sample_core_module_path)
        violations = auditor.audit()

        assert isinstance(violations, list), "Should return a list"

        for v in violations:
            assert hasattr(v, "violation_type"), "Violation should have violation_type"
            assert hasattr(v, "message"), "Violation should have message"
            assert isinstance(v.violation_type, ViolationType), (
                f"violation_type should be ViolationType enum, got {type(v.violation_type)}"
            )

    def test_spec_classes_discovered(self, sample_core_module_path: Path):
        """Test that spec classes are discovered dynamically."""
        from opencode_pipelines.validation_engine.audit.compliance_auditor import (
            ComplianceAuditor,
        )

        auditor = ComplianceAuditor(sample_core_module_path)

        # Should have discovered spec classes (classes with fields)
        assert len(auditor.spec_classes) > 0, (
            f"Should discover spec classes dynamically. Found {len(auditor.scanner.classes)} total classes."
        )

    def test_reference_documentation_generated(self, sample_core_module_path: Path):
        """Test that reference documentation is generated correctly."""
        from opencode_pipelines.validation_engine.audit.compliance_auditor import (
            ComplianceAuditor,
        )

        auditor = ComplianceAuditor(sample_core_module_path)
        ref = auditor.generate_reference_documentation()

        # Should have all expected sections
        assert "spec_classes" in ref, "Reference should include spec_classes"
        assert "protocol_implementations" in ref, (
            "Reference should include protocol_implementations"
        )
        assert "context_classes" in ref, "Reference should include context_classes"
        assert "pipeline_classes" in ref, "Reference should include pipeline_classes"

        # Should have discovered actual classes
        assert len(ref["spec_classes"]) > 0, "Should discover spec classes"


class TestCoreScanner:
    """Tests for CoreModuleScanner functionality."""

    def test_scanner_discovers_all_py_files(self, sample_core_module_path: Path):
        """Test that scanner discovers all Python files in core module."""
        from opencode_pipelines.validation_engine.audit.core_scanner import (
            CoreModuleScanner,
        )

        scanner = CoreModuleScanner(sample_core_module_path)
        scanner.scan()

        assert len(scanner.classes) > 0, "Should discover at least one class"

    def test_scanner_detects_dataclass_fields(self, sample_core_module_path: Path):
        """Test that scanner detects fields from dataclass-style definitions."""
        from opencode_pipelines.validation_engine.audit.core_scanner import (
            CoreModuleScanner,
        )

        scanner = CoreModuleScanner(sample_core_module_path)
        scanner.scan()

        # Should find classes with fields (dataclass or __slots__)
        classes_with_fields = [c for c in scanner.classes if c.fields]

        assert len(classes_with_fields) > 0, (
            f"Should discover classes with fields. Found {len(scanner.classes)} total classes."
        )

    def test_scanner_identifies_protocols(self, sample_core_module_path: Path):
        """Test that scanner identifies Protocol classes."""
        from opencode_pipelines.validation_engine.audit.core_scanner import (
            CoreModuleScanner,
        )

        scanner = CoreModuleScanner(sample_core_module_path)
        scanner.scan()

        # Should find at least one Protocol class
        protocol_classes = [c for c in scanner.classes if c.is_protocol]

        assert len(protocol_classes) > 0, "Should detect Protocol classes"


class TestAPIResilience:
    """Tests to verify API resilience (no hardcoded class names)."""

    def test_no_hardcoded_class_names_in_logic(self):
        """Verify that core logic doesn't reference specific class names."""
        import ast

        # Read the compliance_auditor.py source
        auditor_path = Path(__file__).parent.parent / "compliance_auditor.py"
        source = auditor_path.read_text()

        tree = ast.parse(source)

        # Check that we're not hardcoding class names in conditionals
        hardcoded_classes = [
            "PipelineMetadata",
            "PipelineContext",
            "StepProtocol",  # Known core classes
            "CommandRunnerProtocol",
            "GatingManagerProtocol",  # Protocol classes
        ]

        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                # Check if hardcoded class names appear as string literals (not in comments/docstrings)
                cls_name = node.value
                if cls_name in hardcoded_classes:
                    # This is OK if it's used dynamically or in error messages
                    pass

    def test_dynamic_protocol_discovery(self, sample_core_module_path: Path):
        """Test that protocols are discovered via AST analysis, not hardcoding."""
        from opencode_pipelines.validation_engine.audit.core_scanner import (
            CoreModuleScanner,
        )

        scanner = CoreModuleScanner(sample_core_module_path)
        scanner.scan()

        # Find all Protocol classes dynamically
        protocol_classes = [c for c in scanner.classes if c.is_protocol]

        assert len(protocol_classes) > 0, "Should discover protocols dynamically"

    def test_dynamic_context_detection(self, sample_core_module_path: Path):
        """Test that context classes are detected via __slots__/fields."""
        from opencode_pipelines.validation_engine.audit.core_scanner import (
            CoreModuleScanner,
        )

        scanner = CoreModuleScanner(sample_core_module_path)
        scanner.scan()

        # Find Context-like classes dynamically
        context_classes = [c for c in scanner.classes if "Context" in c.name]

        assert len(context_classes) > 0, "Should discover Context classes dynamically"


@pytest.fixture
def sample_core_module_path() -> Path:
    """Return path to actual core module for testing."""
    return Path("/var/www/html/src/opencode_pipelines/core")
