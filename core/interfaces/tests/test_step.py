"""Tests for StepExecutionProtocol."""

from __future__ import annotations

import pytest
from unittest.mock import MagicMock


class TestStepExecutionProtocolImport:
    """AC-01.05.A: Verify protocol can be imported."""

    def test_protocol_import_succeeds_after_creation(self) -> None:
        """AC-01.05.A: Protocol must be importable."""
        from opencode_pipelines.core.interfaces.step import StepExecutionProtocol

        assert StepExecutionProtocol is not None


class TestStepExecutionProtocolRuntimeCheckable:
    """AC-01.05.B: Verify @runtime_checkable behavior."""

    def test_runtime_checkable_works_with_mock(self) -> None:
        """AC-01.05.B: isinstance() must work with mock implementing protocol methods."""
        from opencode_pipelines.core.interfaces.step import StepExecutionProtocol

        # Use Mock with spec for proper protocol matching
        mock = MagicMock(spec=StepExecutionProtocol)
        assert isinstance(mock, StepExecutionProtocol)

    def test_runtime_checkable_false_without_required_method(self) -> None:
        """Mock without _execute method should not match protocol."""
        from opencode_pipelines.core.interfaces.step import StepExecutionProtocol

        # A plain MagicMock without spec won't match the protocol
        mock = MagicMock()
        assert not isinstance(mock, StepExecutionProtocol)


class TestStepExecutionProtocolStructure:
    """AC-01.05.A: Verify protocol has required methods."""

    def test_protocol_has_execute_method(self) -> None:
        """Protocol must define _execute method."""
        from opencode_pipelines.core.interfaces.step import StepExecutionProtocol

        assert "_execute" in dir(StepExecutionProtocol)

    def test_protocol_has_run_method(self) -> None:
        """Protocol must define run method."""
        from opencode_pipelines.core.interfaces.step import StepExecutionProtocol

        assert "run" in dir(StepExecutionProtocol)

    def test_protocol_has_contains_slug_method(self) -> None:
        """Protocol must define contains_slug method."""
        from opencode_pipelines.core.interfaces.step import StepExecutionProtocol

        assert "contains_slug" in dir(StepExecutionProtocol)


class TestStepExecutionProtocolPackageReexports:
    """Verify package-level re-exports work correctly."""

    def test_package_imports_step_execution_protocol(self) -> None:
        """AC-01.05.A: StepExecutionProtocol must be importable from package level."""
        from opencode_pipelines.core.interfaces import StepExecutionProtocol

        assert StepExecutionProtocol is not None

    def test_package_imports_command_runner_protocol(self) -> None:
        """CommandRunnerProtocol must be importable from package level."""
        from opencode_pipelines.core.interfaces import CommandRunnerProtocol

        assert CommandRunnerProtocol is not None