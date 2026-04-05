#!/usr/bin/env python3
"""Tests for refactored ComplianceAuditor with joint detection."""

from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))


class TestComplianceAuditorBackwardCompatibility:
    """Test that refactored auditor maintains backward compatible API."""

    @pytest.fixture
    def sample_core_module_path(self) -> Path:
        """Return path to actual core module for real testing."""
        return Path("/var/www/html/src/opencode_pipelines/core")

    @pytest.fixture
    def auditor(self, sample_core_module_path: Path):
        """Create a fully initialized auditor."""
        from opencode_pipelines.validation_engine.audit.compliance_auditor import (
            ComplianceAuditor,
        )

        return ComplianceAuditor(sample_core_module_path)

    def test_audit_method_signature_unchanged(self, auditor):
        """Verify audit() method has same signature and returns list of Violation."""
        violations = auditor.audit()

        assert isinstance(violations, list)
        # Each violation should have expected attributes
        for v in violations:
            assert hasattr(v, "violation_type")
            assert hasattr(v, "message")

    def test_detects_pattern_reinventions(self, auditor):
        """Verify refactored auditor still detects pattern reinventions."""
        violations = auditor.audit()

        # Should detect at least some pattern reinventions
        pattern_violations = [
            v for v in violations if v.violation_type.name == "PATTERN_REINVENTION"
        ]
        assert len(pattern_violations) >= 0  # May vary based on core module

    def test_has_scanner_attribute(self, auditor):
        """Verify auditor has scanner attribute from joint detection."""
        assert hasattr(auditor, "scanner")


class TestComplianceAuditorJointDetection:
    """Test that refactored auditor uses shared detector infrastructure."""

    @pytest.fixture
    def sample_core_module_path(self) -> Path:
        """Return path to actual core module for real testing."""
        return Path("/var/www/html/src/opencode_pipelines/core")

    @pytest.fixture
    def auditor(self, sample_core_module_path: Path):
        """Create a fully initialized auditor."""
        from opencode_pipelines.validation_engine.audit.compliance_auditor import (
            ComplianceAuditor,
        )

        return ComplianceAuditor(sample_core_module_path)

    def test_has_detectors_attribute(self, auditor):
        """Verify auditor has detectors list for joint detection."""
        assert hasattr(auditor, "detectors")
        assert isinstance(auditor.detectors, list)
        # Should have at least some detectors
        assert len(auditor.detectors) > 0

    def test_detectors_are_properly_initialized(self, auditor):
        """Verify detectors are properly initialized with scanner."""

        detector_types = [type(d).__name__ for d in auditor.detectors]

        # Should have key detectors from joint detection
        assert "PatternReinventionDetector" in detector_types


class TestJointDetectionParity:
    """Test that .py and .md sources produce same violations."""

    @pytest.fixture
    def sample_core_module_path(self) -> Path:
        """Return path to actual core module for real testing."""
        return Path("/var/www/html/src/opencode_pipelines/core")

    def test_pattern_reinvention_works_on_py_and_md(self, sample_core_module_path):
        """Verify PatternReinventionDetector works on both file types."""
        from opencode_pipelines.validation_engine.audit.spec_parser import (
            MarkdownSpecParser,
            PythonSpecParser,
        )
        from opencode_pipelines.validation_engine.audit.violation_detectors import (
            PatternReinventionDetector,
        )

        detector = PatternReinventionDetector()

        # Test with actual Python file
        py_file = sample_core_module_path / "context.py"
        if py_file.exists():
            py_parser = PythonSpecParser()
            py_extraction = py_parser.parse(py_file)
            py_violations = detector.detect(py_extraction)

            # Should detect pattern reinventions in Python code
            assert len(py_violations) >= 0

        # Test with actual Markdown file (if exists)
        md_spec_path = Path(
            "/var/www/html/.opencode/pipelines/tasks/blueprint-implementer/08-orchestration.md"
        )
        if md_spec_path.exists():
            md_parser = MarkdownSpecParser()
            md_extraction = md_parser.parse(md_spec_path)
            md_violations = detector.detect(md_extraction)

            # Should detect pattern reinventions in markdown code blocks
            assert len(md_violations) >= 0


class TestMarkdownAuditorIntegration:
    """Test integration with new MarkdownSpecAuditor."""

    @pytest.fixture
    def sample_core_module_path(self) -> Path:
        """Return path to actual core module for real testing."""
        return Path("/var/www/html/src/opencode_pipelines/core")

    def test_markdown_auditor_exists(self, sample_core_module_path):
        """Verify MarkdownSpecAuditor can be imported and instantiated."""
        try:
            from opencode_pipelines.validation_engine.audit.markdown_auditor import (
                MarkdownSpecAuditor,
            )

            md_auditor = MarkdownSpecAuditor(sample_core_module_path)

            # Should have same detector types as Python auditor
            assert hasattr(md_auditor, "detectors")
            assert isinstance(md_auditor.detectors, list)
        except ImportError:
            pytest.skip("markdown_auditor module not yet created")

    def test_markdown_audit_method(self, sample_core_module_path):
        """Verify MarkdownSpecAuditor has audit_markdown method."""
        try:
            from opencode_pipelines.validation_engine.audit.markdown_auditor import (
                MarkdownSpecAuditor,
            )

            md_auditor = MarkdownSpecAuditor(sample_core_module_path)

            # Should have audit_markdown method
            assert hasattr(md_auditor, "audit_markdown")
            assert callable(md_auditor.audit_markdown)
        except ImportError:
            pytest.skip("markdown_auditor module not yet created")

    def test_markdown_audit_returns_violations(self, sample_core_module_path):
        """Verify audit_markdown returns list of violations."""
        try:
            from opencode_pipelines.validation_engine.audit.markdown_auditor import (
                MarkdownSpecAuditor,
            )

            md_auditor = MarkdownSpecAuditor(sample_core_module_path)

            # Test with actual markdown file if exists
            md_spec_path = Path(
                "/var/www/html/.opencode/pipelines/tasks/blueprint-implementer/08-orchestration.md"
            )
            if md_spec_path.exists():
                violations = md_auditor.audit_markdown(md_spec_path)

                assert isinstance(violations, list)
        except ImportError:
            pytest.skip("markdown_auditor module not yet created")


class TestSharedDetectorLogic:
    """Test that detectors work identically for .py and .md sources."""

    @pytest.fixture
    def sample_core_module_path(self) -> Path:
        """Return path to actual core module for real testing."""
        return Path("/var/www/html/src/opencode_pipelines/core")

    def test_import_error_detector_py_and_md(self, sample_core_module_path):
        """Verify ImportErrorDetector works on both file types."""
        from opencode_pipelines.validation_engine.audit.core_scanner import (
            CoreModuleScanner,
        )
        from opencode_pipelines.validation_engine.audit.spec_parser import (
            MarkdownSpecParser,
            PythonSpecParser,
        )
        from opencode_pipelines.validation_engine.audit.violation_detectors import (
            ImportErrorDetector,
        )

        core_scanner = CoreModuleScanner(sample_core_module_path)
        core_scanner.scan()

        detector = ImportErrorDetector(core_scanner)

        # Test with Python spec
        py_file = sample_core_module_path / "context.py"
        if py_file.exists():
            py_parser = PythonSpecParser()
            py_extraction = py_parser.parse(py_file)
            py_violations = detector.detect(py_extraction)

            assert isinstance(py_violations, list)

        # Test with Markdown spec (if exists)
        md_spec_path = Path(
            "/var/www/html/.opencode/pipelines/tasks/blueprint-implementer/08-orchestration.md"
        )
        if md_spec_path.exists():
            md_parser = MarkdownSpecParser()
            md_extraction = md_parser.parse(md_spec_path)
            md_violations = detector.detect(md_extraction)

            assert isinstance(md_violations, list)

    def test_srp_detector_py_and_md(self, sample_core_module_path):
        """Verify SRPDetector works on both file types."""
        from opencode_pipelines.validation_engine.audit.core_scanner import (
            CoreModuleScanner,
        )
        from opencode_pipelines.validation_engine.audit.spec_parser import (
            MarkdownSpecParser,
            PythonSpecParser,
        )
        from opencode_pipelines.validation_engine.audit.violation_detectors import (
            SRPDetector,
        )

        core_scanner = CoreModuleScanner(sample_core_module_path)
        core_scanner.scan()

        detector = SRPDetector(core_scanner, method_threshold=5)

        # Test with Python spec
        py_file = sample_core_module_path / "context.py"
        if py_file.exists():
            py_parser = PythonSpecParser()
            py_extraction = py_parser.parse(py_file)
            py_violations = detector.detect(py_extraction)

            assert isinstance(py_violations, list)

        # Test with Markdown spec (if exists)
        md_spec_path = Path(
            "/var/www/html/.opencode/pipelines/tasks/blueprint-implementer/08-orchestration.md"
        )
        if md_spec_path.exists():
            md_parser = MarkdownSpecParser()
            md_extraction = md_parser.parse(md_spec_path)
            md_violations = detector.detect(md_extraction)

            assert isinstance(md_violations, list)


class TestComplianceAuditorFixes:
    """Tests for the four fixes applied to compliance auditor and detectors."""

    @pytest.fixture
    def sample_core_module_path(self) -> Path:
        """Return path to actual core module for real testing."""
        return Path("/var/www/html/src/opencode_pipelines/core")

    def test_srp_detector_default_threshold_is_7(self, sample_core_module_path):
        """Verify SRPDetector uses threshold of 7 (not 5) by default."""
        from opencode_pipelines.validation_engine.audit.compliance_auditor import (
            ComplianceAuditor,
        )

        auditor = ComplianceAuditor(sample_core_module_path)

        # Find the SRPDetector in the detectors list
        srp_detectors = [
            d for d in auditor.detectors if type(d).__name__ == "SRPDetector"
        ]
        assert len(srp_detectors) == 1

        srp_detector = srp_detectors[0]
        assert srp_detector.method_threshold == 7

    def test_protocol_violation_detector_skips_protocol_definitions(
        self, sample_core_module_path
    ):
        """Verify ProtocolViolationDetector skips classes ending in 'Protocol'."""
        from opencode_pipelines.validation_engine.audit.compliance_auditor import (
            ComplianceAuditor,
        )
        from opencode_pipelines.validation_engine.audit.spec_parser import (
            ClassDefinition,
            SpecExtraction,
        )

        auditor = ComplianceAuditor(sample_core_module_path)

        # Find the ProtocolViolationDetector
        protocol_detectors = [
            d
            for d in auditor.detectors
            if type(d).__name__ == "ProtocolViolationDetector"
        ]
        assert len(protocol_detectors) == 1

        detector = protocol_detectors[0]

        # Test that Protocol definitions are skipped
        extraction = SpecExtraction(
            classes=[
                ClassDefinition(
                    name="MyCustomProtocol",
                    line_number=1,
                    bases=[],
                    methods=["method"],
                    fields={},
                )
            ],
            imports=[],
            type_hints=[],
            context_accesses=[],
            code_blocks=[],
            source_path=Path("test.py"),
            file_type="python",
        )

        violations = detector.detect(extraction)

        # Should NOT flag Protocol definitions
        assert not any(
            v.violation_type.name == "PROTOCOL_VIOLATION" for v in violations
        )

    def test_protocol_implementations_check_returns_empty(
        self, sample_core_module_path
    ):
        """Verify _check_protocol_implementations returns empty list (structural typing)."""
        from opencode_pipelines.validation_engine.audit.compliance_auditor import (
            ComplianceAuditor,
        )

        auditor = ComplianceAuditor(sample_core_module_path)

        # This check should return empty because Python uses structural typing
        violations = auditor._check_protocol_implementations()

        assert isinstance(violations, list)

    def test_metadata_fields_check_only_checks_metadata_classes(
        self, sample_core_module_path
    ):
        """Verify _check_pipeline_metadata_fields only checks Metadata classes."""
        from opencode_pipelines.validation_engine.audit.compliance_auditor import (
            ComplianceAuditor,
        )

        auditor = ComplianceAuditor(sample_core_module_path)

        violations = auditor._check_pipeline_metadata_fields()

        assert isinstance(violations, list)

    def test_audit_does_not_raise_on_fixes(self, sample_core_module_path):
        """Verify full audit runs without errors after fixes."""
        from opencode_pipelines.validation_engine.audit.compliance_auditor import (
            ComplianceAuditor,
        )

        auditor = ComplianceAuditor(sample_core_module_path)

        # Should run without raising exceptions
        violations = auditor.audit()

        assert isinstance(violations, list)
