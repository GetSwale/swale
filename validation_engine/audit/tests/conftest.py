"""Test fixtures for validation_engine audit module."""

from pathlib import Path

import pytest


@pytest.fixture
def mock_core_class_info() -> list["CoreClassInfo"]:
    """Create mock CoreClassInfo objects for testing."""
    from opencode_pipelines.validation_engine.audit.core_scanner import CoreClassInfo

    return [
        CoreClassInfo(
            name="PipelineMetadata",
            file_path="core/models/metadata.py",
            line_number=10,
            purpose="Metadata model for pipeline execution",
            key_methods=["to_dict", "from_dict"],
            fields={"run_id": "str", "status": "str", "created_at": "datetime"},
            is_protocol=False,
        ),
        CoreClassInfo(
            name="PipelineContext",
            file_path="core/context.py",
            line_number=25,
            purpose="Execution context for pipeline steps",
            key_methods=["get_state", "set_state"],
            fields={"state": "dict", "metadata": "PipelineMetadata"},
            is_protocol=False,
        ),
        CoreClassInfo(
            name="StepProtocol",
            file_path="core/protocols.py",
            line_number=50,
            purpose="Protocol for pipeline step execution",
            key_methods=["execute", "validate"],
            fields={},
            is_protocol=True,
        ),
        CoreClassInfo(
            name="LoopExecutionStrategy",
            file_path="core/strategies.py",
            line_number=75,
            purpose="Strategy for looping execution patterns",
            key_methods=["loop", "break_condition"],
            fields={"max_iterations": "int"},
            is_protocol=False,
        ),
    ]


@pytest.fixture
def sample_core_module_path() -> Path:
    """Create a sample core module path for testing.

    Uses the actual core module from the test environment.
    """
    # Use the actual core module path that tests expect
    return Path("/var/www/html/src/opencode_pipelines/core")


@pytest.fixture
def scanner_with_fixtures(sample_core_module_path: Path) -> "CoreModuleScanner":
    """Create a scanner instance and run it on the core module."""
    from opencode_pipelines.validation_engine.audit.core_scanner import (
        CoreModuleScanner,
    )

    scanner = CoreModuleScanner(sample_core_module_path)
    scanner.scan()
    return scanner


@pytest.fixture
def full_compliance_auditor(sample_core_module_path: Path) -> "ComplianceAuditor":
    """Create fully initialized auditor for comprehensive testing.

    This fixture provides a complete audit environment with real scanning
    and protocol detection against the actual core module.
    """
    from opencode_pipelines.validation_engine.audit.compliance_auditor import (
        ComplianceAuditor,
    )

    return ComplianceAuditor(sample_core_module_path)


@pytest.fixture
def mock_core_module_path() -> Path:
    """Return path to mock core module directory for unit testing."""
    # Use same path as sample but tests use this name for clarity
    return Path("/var/www/html/src/opencode_pipelines/core")


@pytest.fixture
def simple_auditor_with_mock_classes(
    mock_core_module_path: Path,
) -> "ComplianceAuditor":
    """Create auditor with basic mock class setup.

    This fixture provides a simpler test environment for unit-level tests
    that don't need full core module scanning.
    """
    from opencode_pipelines.validation_engine.audit.compliance_auditor import (
        ComplianceAuditor,
    )

    return ComplianceAuditor(mock_core_module_path)


@pytest.fixture
def fake_auditor() -> "ComplianceAuditor":
    """Create mock auditor for testing."""
    from opencode_pipelines.validation_engine.audit.compliance_auditor import (
        ComplianceAuditor,
    )

    return ComplianceAuditor(sample_core_module_path())


@pytest.fixture
def sample_violation() -> "ViolationType":
    """Create sample violation for testing."""
    from opencode_pipelines.validation_engine.audit.violations import ViolationType

    return ViolationType.MISSING_IMPLEMENTATION
