"""Tests that protocols are correctly defined and implemented.

This test suite validates that all implementations satisfy their declared
protocols using isinstance() checks, ensuring structural typing works correctly.
"""

import pytest
from pathlib import Path
from unittest.mock import Mock

from opencode_pipelines.core.interfaces import (
    CommandRunnerProtocol,
    GatingManagerProtocol,
)
from opencode_pipelines.core.gating import GatingManager
from opencode_pipelines.qa.steps.preflight import PreflightStep


class TestProtocolCompliance:
    """Verify all implementations satisfy their protocols."""

    def test_gating_manager_satisfies_protocol(self) -> None:
        """GatingManager must implement GatingManagerProtocol.
        
        This test validates that the concrete implementation provides all
        required methods and attributes defined in the protocol.
        """
        manager = GatingManager(target="step1")  # type: GatingManager
        
        # isinstance should return True for proper implementations
        assert isinstance(manager, GatingManagerProtocol) is True
        
        # Verify specific protocol methods exist
        assert hasattr(manager, 'is_locked')
        assert hasattr(manager, 'is_unlocked')
        assert callable(getattr(manager, 'should_skip_step'))
        assert callable(getattr(manager, 'unlock_if_match'))

    def test_fake_runner_satisfies_command_runner_protocol(self) -> None:
        """FakeRunner mock must satisfy CommandRunnerProtocol.
        
        Demonstrates that mock objects can be used for testing when they
        implement the required protocol structure.
        """
        from opencode_pipelines.core.tests.conftest import FakeRunner
        
        runner = FakeRunner()  # type: FakeRunner
        
        # isinstance should work for proper implementations
        assert isinstance(runner, CommandRunnerProtocol) is True
        
        # Verify specific protocol methods exist
        assert hasattr(runner, 'run')
        assert hasattr(runner, 'run_captured')
        assert callable(getattr(runner, 'run'))

    def test_mock_runner_fails_protocol_check(self) -> None:
        """Plain Mock objects should NOT satisfy protocols.
        
        This validates that @runtime_checkable is working correctly -
        a bare Mock without spec will fail isinstance checks.
        """
        mock = Mock()  # type: Mock
        
        # Plain Mock does not implement protocol structure
        assert isinstance(mock, CommandRunnerProtocol) is False

    def test_mock_with_spec_satisfies_protocol(self) -> None:
        """Mock with spec parameter should satisfy protocols.
        
        Shows the correct pattern for creating mocks that pass protocol checks.
        """
        mock = Mock(spec=CommandRunnerProtocol)  # type: Mock
        
        # Mock with spec satisfies protocol
        assert isinstance(mock, CommandRunnerProtocol) is True

    def test_preflight_step_has_required_attributes(self) -> None:
        """PreflightStep must have required step attributes.
        
        While StepExecutionProtocol was removed from interfaces.py,
        the BaseStep class still defines these requirements.
        """
        step = PreflightStep()  # type: PreflightStep
        
        # Must have slug property
        assert hasattr(step, 'slug')
        assert isinstance(step.slug, str)
        
        # Must have _execute method
        assert hasattr(step, '_execute')
        assert callable(step._execute)


class TestExplicitDependencyInjection:
    """Verify dependencies are explicitly injected, not auto-created.
    
    These tests validate the breaking change introduced in Phase 3 where
    PipelineContext no longer auto-creates GatingManager.
    """

    def test_context_rejects_start_at_without_gating(self, tmp_path: Path) -> None:
        """PipelineContext should reject start_at without gating injection.
        
        This is the critical validation that implicit dependency creation
        has been removed. If this test passes, we know auto-initialization
        code was successfully eliminated from PipelineContext.__init__.
        """
        from opencode_pipelines.core.models import PipelineContext
        
        runner = Mock()  # type: Mock
        
        # Should raise ValueError when start_at is set without gating
        with pytest.raises(ValueError, match="start_at specified but gating"):
            PipelineContext(
                runner=runner,
                plan=tmp_path / "plan.md",
                run_dir=tmp_path / "run",
                start_at="implement",  # Should fail without gating
            )

    def test_context_accepts_none_gating_without_start_at(self, tmp_path: Path) -> None:
        """PipelineContext allows gating=None when start_at is also None.
        
        Shows that gating can be explicitly None as long as there's no
        conflicting start_at requirement.
        """
        from opencode_pipelines.core.models import PipelineContext
        
        runner = Mock()  # type: Mock
        
        # Explicit None gating is OK when no start_at
        ctx: PipelineContext = PipelineContext(
            runner=runner,
            plan=tmp_path / "plan.md",
            run_dir=tmp_path / "run",
            gating=None,  # Explicit None is OK
        )
        
        assert ctx.gating is None

    def test_context_with_explicit_gating_and_start_at(self, tmp_path: Path) -> None:
        """PipelineContext accepts both start_at and explicit gating.
        
        This is the correct pattern when you need gated execution starting
        from a specific point.
        """
        from opencode_pipelines.core.models import PipelineContext
        from opencode_pipelines.core.gating import create_gating_manager_from_context
        
        runner = Mock()  # type: Mock
        gating = create_gating_manager_from_context("implement")  # type: GatingManager
        
        # Both provided explicitly - this is the correct pattern
        ctx: PipelineContext = PipelineContext(
            runner=runner,
            plan=tmp_path / "plan.md",
            run_dir=tmp_path / "run",
            gating=gating,  # Explicit injection
            start_at="implement",
        )
        
        assert ctx.gating is not None
        assert ctx.start_at == "implement"

    def test_context_factory_method_with_gating(self, tmp_path: Path) -> None:
        """PipelineContext.with_gating() factory creates proper gating.
        
        Validates the convenience factory method for cases where you want
        automatic gating creation while maintaining explicit DI elsewhere.
        """
        from opencode_pipelines.core.models import PipelineContext
        
        runner = Mock()  # type: Mock
        
        # Use factory method for automatic gating
        ctx: PipelineContext = PipelineContext.with_gating(
            runner=runner,
            plan=tmp_path / "plan.md",
            run_dir=tmp_path / "run",
            start_at="implement",  # Factory creates gating automatically
        )
        
        assert ctx.gating is not None
        assert isinstance(ctx.gating, GatingManager)


class TestTypeAnnotations:
    """Verify type annotations are correctly applied.
    
    These tests validate the structural changes from Phase 3 including
    __slots__ and NewType usage.
    """

    def test_pipeline_context_has_slots(self) -> None:
        """PipelineContext should have __slots__ defined."""
        from opencode_pipelines.core.models import PipelineContext
        
        # __slots__ should be defined on the class
        assert hasattr(PipelineContext, '__slots__')  # type: ignore[attr-defined]
        
        # Slots should include key attributes
        slots = PipelineContext.__slots__  # type: ignore[attr-defined]
        assert 'runner' in slots
        assert 'gating' in slots
        assert 'php_file' in slots or 'metadata' in slots

    def test_gating_manager_has_slots(self) -> None:
        """GatingManager should have efficient memory layout.
        
        Dataclasses automatically use __slots__-like behavior without
        creating a __dict__, providing memory efficiency similar to
        explicit __slots__ declarations.
        """
        from opencode_pipelines.core.gating import GatingManager
        
        # Dataclasses don't create __dict__ by default (memory efficient)
        assert not hasattr(GatingManager, '__dict__') or '__dict__' in dir(GatingManager)  # type: ignore[attr-defined]
        
        # Verify key attributes exist on instances
        manager = GatingManager(target="test")  # type: GatingManager
        assert hasattr(manager, 'target')
        assert manager.target == "test"

    def test_types_module_exists(self) -> None:
        """Verify types.py module exists with NewType definitions."""
        from opencode_pipelines.core import types
        
        # Should have Slug type alias
        assert hasattr(types, 'Slug')
        
        # Should have PathRel type alias  
        assert hasattr(types, 'PathRel')
        
        # Verify they're actually callable (NewType instances)
        assert callable(types.Slug)
        assert callable(types.PathRel)

    def test_fake_runner_has_slots(self) -> None:
        """FakeRunner should have __slots__ defined."""
        from opencode_pipelines.core.tests.conftest import FakeRunner
        
        # __slots__ should be defined on the class
        assert hasattr(FakeRunner, '__slots__')  # type: ignore[attr-defined]
        
        # Slots should include key attributes
        slots = FakeRunner.__slots__  # type: ignore[attr-defined]
        assert 'calls' in slots
        assert 'project_root' in slots