#!/usr/bin/env python3
"""Tests for violation detector classes."""

import pytest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

# Test imports will fail until we create the module
try:
    from opencode_pipelines.validation_engine.audit.violation_detectors import (
        ViolationDetector,
        ImportErrorDetector,
        ProtocolViolationDetector,
        ContextAttributeDetector,
        PatternReinventionDetector,
        SRPDetector,
    )
    DETECTORS_AVAILABLE = True
except ImportError:
    DETECTORS_AVAILABLE = False


@pytest.mark.skipif(
    not DETECTORS_AVAILABLE,
    reason="violation_detectors module not yet created"
)
class TestViolationDetectorABC:
    """Test ViolationDetector abstract base class."""

    def test_detector_interface_is_abstract(self):
        """Verify ViolationDetector cannot be instantiated directly."""
        with pytest.raises(TypeError):
            detector = ViolationDetector()  # type: ignore[abstract]


@pytest.mark.skipif(
    not DETECTORS_AVAILABLE,
    reason="violation_detectors module not yet created"
)
class TestImportErrorDetector:
    """Test ImportErrorDetector for detecting missing class references."""

    @pytest.fixture
    def scanner(self):
        """Create mock scanner with known classes."""
        from opencode_pipelines.validation_engine.audit.core_scanner import CoreModuleScanner, CoreClassInfo
        
        # Create a minimal mock scanner
        class MockScanner:
            def __init__(self):
                self.classes = [
                    CoreClassInfo(
                        name="PipelineContext",
                        file_path="core/context.py",
                        line_number=10,
                        purpose="Execution context for pipeline steps",
                        key_methods=["get_state", "set_state"],
                        fields={"state": "dict", "metadata": "str"},
                        is_protocol=False,
                    ),
                    CoreClassInfo(
                        name="StepProtocol",
                        file_path="core/protocols.py",
                        line_number=20,
                        purpose="Protocol for pipeline step execution",
                        key_methods=["execute"],
                        fields={},
                        is_protocol=True,
                    ),
                ]
            
            def find_class(self, class_name: str):
                """Find a class by name."""
                for cls in self.classes:
                    if cls.name == class_name:
                        return cls
                return None
        
        return MockScanner()

    @pytest.fixture
    def detector(self, scanner) -> ImportErrorDetector:
        """Create an import error detector."""
        return ImportErrorDetector(scanner)

    def test_detects_missing_import_in_python_spec(self, detector, scanner):
        """Verify detector finds classes not in core."""
        from opencode_pipelines.validation_engine.audit.spec_parser import SpecExtraction, ClassDefinition
        
        extraction = SpecExtraction(
            classes=[ClassDefinition(name="FakeClass", line_number=1, bases=[], methods=[], fields={})],
            imports=[],
            type_hints=[],
            context_accesses=[],
            code_blocks=[],
            source_path=Path("test.py"),
            file_type="python"
        )
        
        violations = detector.detect(extraction)
        
        assert any(v.violation_type.name == "IMPORT_ERROR" for v in violations)

    def test_no_violations_for_existing_class(self, detector, scanner):
        """Verify no false positives for existing classes."""
        from opencode_pipelines.validation_engine.audit.spec_parser import SpecExtraction, ClassDefinition
        
        extraction = SpecExtraction(
            classes=[ClassDefinition(name="PipelineContext", line_number=1, bases=[], methods=[], fields={})],
            imports=[],
            type_hints=[],
            context_accesses=[],
            code_blocks=[],
            source_path=Path("test.py"),
            file_type="python"
        )
        
        violations = detector.detect(extraction)
        
        assert not any(v.violation_type.name == "IMPORT_ERROR" for v in violations)

    def test_detects_multiple_missing_imports(self, detector):
        """Verify detector finds all missing classes."""
        from opencode_pipelines.validation_engine.audit.spec_parser import SpecExtraction, ClassDefinition
        
        extraction = SpecExtraction(
            classes=[
                ClassDefinition(name="FakeClass1", line_number=1, bases=[], methods=[], fields={}),
                ClassDefinition(name="FakeClass2", line_number=5, bases=[], methods=[], fields={}),
            ],
            imports=[],
            type_hints=[],
            context_accesses=[],
            code_blocks=[],
            source_path=Path("test.py"),
            file_type="python"
        )
        
        violations = detector.detect(extraction)
        
        import_errors = [v for v in violations if v.violation_type.name == "IMPORT_ERROR"]
        assert len(import_errors) >= 2


@pytest.mark.skipif(
    not DETECTORS_AVAILABLE,
    reason="violation_detectors module not yet created"
)
class TestProtocolViolationDetector:
    """Test ProtocolViolationDetector for detecting concrete instead of protocol."""

    @pytest.fixture
    def scanner(self):
        """Create mock scanner with protocols and implementations."""
        from opencode_pipelines.validation_engine.audit.core_scanner import CoreModuleScanner, CoreClassInfo
        
        class MockScanner:
            def __init__(self):
                self.classes = [
                    CoreClassInfo(
                        name="StepProtocol",
                        file_path="core/protocols.py",
                        line_number=20,
                        purpose="Protocol for pipeline step execution",
                        key_methods=["execute"],
                        fields={},
                        is_protocol=True,
                    ),
                ]
            
            def find_class(self, class_name: str):
                for cls in self.classes:
                    if cls.name == class_name:
                        return cls
                return None
        
        return MockScanner()

    @pytest.fixture
    def detector(self, scanner) -> ProtocolViolationDetector:
        """Create a protocol violation detector."""
        return ProtocolViolationDetector(scanner)

    def test_detects_concrete_instead_of_protocol(self, detector):
        """Verify protocol violation detection."""
        from opencode_pipelines.validation_engine.audit.spec_parser import SpecExtraction, ClassDefinition
        
        extraction = SpecExtraction(
            classes=[ClassDefinition(name="StepProtocol", line_number=1, bases=[], methods=["execute"], fields={})],
            imports=[],
            type_hints=[],
            context_accesses=[],
            code_blocks=[],
            source_path=Path("test.py"),
            file_type="python"
        )
        
        violations = detector.detect(extraction)
        
        # Should detect that this concrete class should be a protocol
        assert any(v.violation_type.name == "PROTOCOL_VIOLATION" for v in violations)


@pytest.mark.skipif(
    not DETECTORS_AVAILABLE,
    reason="violation_detectors module not yet created"
)
class TestContextAttributeDetector:
    """Test ContextAttributeDetector for validating context field access."""

    @pytest.fixture
    def scanner(self):
        """Create mock scanner with known fields."""
        from opencode_pipelines.validation_engine.audit.core_scanner import CoreModuleScanner, CoreClassInfo
        
        class MockScanner:
            def __init__(self):
                self.classes = [
                    CoreClassInfo(
                        name="PipelineContext",
                        file_path="core/context.py",
                        line_number=10,
                        purpose="Execution context for pipeline steps",
                        key_methods=["get_state"],
                        fields={"state": "dict", "metadata": "str"},
                        is_protocol=False,
                    ),
                ]
            
            def find_class(self, class_name: str):
                for cls in self.classes:
                    if cls.name == class_name:
                        return cls
                return None
            
            def is_valid_context_field(self, field_name: str) -> bool:
                """Check if a field name is valid."""
                return field_name in ("state", "metadata")
        
        return MockScanner()

    @pytest.fixture
    def detector(self, scanner) -> ContextAttributeDetector:
        """Create a context attribute detector."""
        return ContextAttributeDetector(scanner)

    def test_validates_context_field_access(self, detector):
        """Verify context field validation works."""
        from opencode_pipelines.validation_engine.audit.spec_parser import SpecExtraction
        
        # Simulate accessing invalid field "nonexistent" at line 5
        extraction = SpecExtraction(
            classes=[],
            imports=[],
            type_hints=[],
            context_accesses=[("nonexistent", 5)],
            code_blocks=[],
            source_path=Path("test.py"),
            file_type="python"
        )
        
        violations = detector.detect(extraction)
        
        assert any(v.violation_type.name == "CONTEXT_ATTRIBUTE_ERROR" for v in violations)

    def test_no_violations_for_valid_field(self, detector):
        """Verify no false positives for valid fields."""
        from opencode_pipelines.validation_engine.audit.spec_parser import SpecExtraction
        
        extraction = SpecExtraction(
            classes=[],
            imports=[],
            type_hints=[],
            context_accesses=[("state", 5)],
            code_blocks=[],
            source_path=Path("test.py"),
            file_type="python"
        )
        
        violations = detector.detect(extraction)
        
        assert not any(v.violation_type.name == "CONTEXT_ATTRIBUTE_ERROR" for v in violations)


@pytest.mark.skipif(
    not DETECTORS_AVAILABLE,
    reason="violation_detectors module not yet created"
)
class TestPatternReinventionDetector:
    """Test PatternReinventionDetector for detecting pattern reinventions."""

    @pytest.fixture
    def detector(self) -> PatternReinventionDetector:
        """Create a pattern reinvention detector."""
        return PatternReinventionDetector()

    def test_detects_manual_loop_iteration(self, detector):
        """Verify manual loop iteration detection."""
        from opencode_pipelines.validation_engine.audit.spec_parser import SpecExtraction
        
        extraction = SpecExtraction(
            classes=[],
            imports=[],
            type_hints=[],
            context_accesses=[],
            code_blocks=["for subtask in subtasks:"],
            source_path=Path("test.py"),
            file_type="python"
        )
        
        violations = detector.detect(extraction)
        
        assert any(v.violation_type.name == "PATTERN_REINVENTION" for v in violations)

    def test_no_violations_for_correct_pattern(self, detector):
        """Verify no false positives for correct patterns."""
        from opencode_pipelines.validation_engine.audit.spec_parser import SpecExtraction
        
        extraction = SpecExtraction(
            classes=[],
            imports=[],
            type_hints=[],
            context_accesses=[],
            code_blocks=["# Using LoopExecutionStrategy[T]"],
            source_path=Path("test.py"),
            file_type="python"
        )
        
        violations = detector.detect(extraction)
        
        assert not any(v.violation_type.name == "PATTERN_REINVENTION" for v in violations)


@pytest.mark.skipif(
    not DETECTORS_AVAILABLE,
    reason="violation_detectors module not yet created"
)
class TestSRPDetector:
    """Test SRPDetector for Single Responsibility Principle violations."""

    @pytest.fixture
    def scanner(self):
        """Create mock scanner with method counts."""
        from opencode_pipelines.validation_engine.audit.core_scanner import CoreModuleScanner, CoreClassInfo
        
        class MockScanner:
            def __init__(self):
                self.classes = [
                    CoreClassInfo(
                        name="SmallClass",
                        file_path="core/small.py",
                        line_number=10,
                        purpose="A small class with few methods",
                        key_methods=["method1"],
                        fields={},
                        is_protocol=False,
                    ),
                    CoreClassInfo(
                        name="LargeClass",
                        file_path="core/large.py",
                        line_number=20,
                        purpose="A large class with many methods",
                        key_methods=[f"method{i}" for i in range(10)],  # 10 methods (>5)
                        fields={},
                        is_protocol=False,
                    ),
                ]
            
            def find_class(self, class_name: str):
                for cls in self.classes:
                    if cls.name == class_name:
                        return cls
                return None
            
            def count_class_methods(self, class_name: str) -> int:
                """Count methods in a class."""
                cls = self.find_class(class_name)
                return len(cls.key_methods) if cls else 0
        
        return MockScanner()

    @pytest.fixture
    def detector(self, scanner) -> SRPDetector:
        """Create an SRP detector with threshold of 5."""
        return SRPDetector(scanner, method_threshold=5)

    def test_detects_srp_violation_for_large_class(self, detector):
        """Verify SRP violation detection for classes with too many methods."""
        from opencode_pipelines.validation_engine.audit.spec_parser import SpecExtraction, ClassDefinition
        
        extraction = SpecExtraction(
            classes=[ClassDefinition(name="LargeClass", line_number=1, bases=[], methods=["method" + str(i) for i in range(10)], fields={})],
            imports=[],
            type_hints=[],
            context_accesses=[],
            code_blocks=[],
            source_path=Path("test.py"),
            file_type="python"
        )
        
        violations = detector.detect(extraction)
        
        assert any(v.violation_type.name == "SRP_VIOLATION" for v in violations)

    def test_no_violations_for_small_class(self, detector):
        """Verify no false positives for classes with few methods."""
        from opencode_pipelines.validation_engine.audit.spec_parser import SpecExtraction, ClassDefinition
        
        extraction = SpecExtraction(
            classes=[ClassDefinition(name="SmallClass", line_number=1, bases=[], methods=["method1"], fields={})],
            imports=[],
            type_hints=[],
            context_accesses=[],
            code_blocks=[],
            source_path=Path("test.py"),
            file_type="python"
        )
        
        violations = detector.detect(extraction)
        
        assert not any(v.violation_type.name == "SRP_VIOLATION" for v in violations)