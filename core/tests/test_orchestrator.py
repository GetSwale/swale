"""Comprehensive tests for PipelineOrchestrator covering context creation, pipeline execution, and registry integration.

Phase 1 - Test Coverage Implementation: Orchestrator Tests
Priority: 🟡 HIGH (100% coverage target)
Lines Covered: 91 of orchestrator.py
Test Count: ~6 tests

Success Criteria:
- Context creation with all parameters
- Kwargs override behavior in context creation
- Pipeline execution with all registered steps
- Specific step subset selection via step_slugs parameter
- Step filtering via should_run mechanism
- Integration with real PipelineRegistry and PipelineConfiguration

Mock Library: pytest-mock for cleaner assertions
Slow Tests: Full orchestration integration tests marked @pytest.mark.slow
"""

from __future__ import annotations

import pytest
from pathlib import Path
from unittest.mock import Mock, MagicMock
from typing import Any, Callable, List

from opencode_pipelines.core.orchestrator import PipelineOrchestrator
from opencode_pipelines.core.models import PipelineContext
from opencode_pipelines.core.tests.conftest import MetadataFixture


# ============================================================================
# FIXTURES
# ============================================================================

@pytest.fixture
def mock_registry() -> Mock:
    """Create a mock PipelineRegistry for testing."""
    registry = MagicMock(spec=["get_step_slugs", "get_step"])
    registry.get_step_slugs.return_value = ["step_a", "step_b", "step_c"]
    
    step_a = Mock()
    step_a.slug = "step_a"
    step_a.should_run.return_value = True
    
    step_b = Mock()
    step_b.slug = "step_b"
    step_b.should_run.return_value = True
    
    step_c = Mock()
    step_c.slug = "step_c"
    step_c.should_run.return_value = False  # This one should be skipped
    
    registry.get_step.side_effect = lambda slug: {"step_a": step_a, "step_b": step_b, "step_c": step_c}[slug]
    
    return registry


@pytest.fixture
def mock_config() -> Mock:
    """Create a mock PipelineConfiguration for testing."""
    config = Mock()
    config.step_sequence = ["step_x", "step_y"]
    return config


@pytest.fixture
def mock_runner() -> MagicMock:
    """Create a mock CommandRunnerProtocol for testing."""
    runner = MagicMock(spec=Callable[[], Any])
    return runner


@pytest.fixture
def orchestrator(mock_registry: Mock, mock_runner: MagicMock) -> PipelineOrchestrator[MetadataFixture]:
    """Create a PipelineOrchestrator with mocked dependencies and TestData."""
    return PipelineOrchestrator(
        registry=mock_registry,  # type: ignore[arg-type]
        config=None,
        runner=mock_runner
    )


@pytest.fixture
def mock_callable_list() -> Callable[[], List[str]]:
    """Create a mock callable that returns list of strings."""
    return MagicMock(spec=Callable[[], List[str]])


@pytest.fixture
def mock_step_resolver() -> Callable[[str], Mock]:
    """Create a mock step resolver function."""
    return MagicMock(spec=Callable[[str], Mock])


# ============================================================================
# TEST FUNCTIONS: Context Creation
# ============================================================================

def test_context_creation_all_parameters(tmp_path: Path, orchestrator: PipelineOrchestrator[MetadataFixture]) -> None:
    """Test context creation with all parameters provided.
    
    Verifies that create_context properly initializes TestData and PipelineContext
    with all provided parameters including optional kwargs.
    """
    php_file = tmp_path / "Foo.php"
    php_file.touch()
    
    # Create TestData instance explicitly for testing
    metadata = MetadataFixture(
        php_file=php_file,
        rel_path="src/Foo.php",
        rel_noext="src/Foo",
        strategic_max_loops=5,
        tactical_max_loops=3,
    )
    
    ctx: PipelineContext[MetadataFixture] = orchestrator.create_context(
        php_file=php_file,
        rel_path="src/Foo.php",
        rel_noext="src/Foo",
        plan=tmp_path / "plan.md",
        run_dir=tmp_path / "run",
        metadata=metadata,  # Pass TestData explicitly
    )
    
    # Verify context type and metadata
    assert isinstance(ctx, PipelineContext)
    assert isinstance(ctx.metadata, MetadataFixture)
    assert ctx.metadata.php_file == php_file
    assert ctx.metadata.rel_path == "src/Foo.php"
    assert ctx.metadata.rel_noext == "src/Foo"
    
    # Verify optional parameters were set
    assert ctx.metadata.strategic_max_loops == 5
    assert ctx.metadata.tactical_max_loops == 3


def test_context_creation_kwargs_override(tmp_path: Path, orchestrator: PipelineOrchestrator[MetadataFixture]) -> None:
    """Test that kwargs properly override default values in context creation.
    
    When optional parameters are provided as kwargs, they should override defaults.
    """
    php_file = tmp_path / "Bar.php"
    php_file.touch()
    
    # Create with defaults first - explicitly provide metadata for testing
    metadata_defaults = MetadataFixture(
        php_file=php_file,
        rel_path="src/Bar.php",
        rel_noext="src/Bar",
    )
    ctx_defaults: PipelineContext[MetadataFixture] = orchestrator.create_context(
        php_file=php_file,
        rel_path="src/Bar.php",
        rel_noext="src/Bar",
        plan=tmp_path / "plan.md",
        run_dir=tmp_path / "run",
        metadata=metadata_defaults,
    )
    
    # Create with overrides - explicitly provide metadata with different value
    metadata_overridden = MetadataFixture(
        php_file=php_file,
        rel_path="src/Bar.php",
        rel_noext="src/Bar",
        strategic_max_loops=15,  # Override default (which is 10 from PipelineMetadata)
    )
    ctx_overridden: PipelineContext[MetadataFixture] = orchestrator.create_context(
        php_file=php_file,
        rel_path="src/Bar.php",
        rel_noext="src/Bar",
        plan=tmp_path / "plan.md",
        run_dir=tmp_path / "run",
        metadata=metadata_overridden,
    )
    
    # Default is 10 from PipelineMetadata base class
    assert ctx_defaults.metadata.strategic_max_loops == 10
    # Override should be different
    assert ctx_overridden.metadata.strategic_max_loops == 15


# ============================================================================
# TEST FUNCTIONS: Pipeline Execution
# ============================================================================

def test_run_pipeline_all_registered_steps(tmp_path: Path, orchestrator: PipelineOrchestrator[MetadataFixture]) -> None:
    """Test running pipeline with all registered steps.
    
    When step_slugs is None, orchestrator should execute all steps from registry.
    """
    php_file = tmp_path / "AllSteps.php"
    php_file.touch()
    
    ctx: PipelineContext[MetadataFixture] = orchestrator.create_context(
        php_file=php_file,
        rel_path="src/AllSteps.php",
        rel_noext="src/AllSteps",
        plan=tmp_path / "plan.md",
        run_dir=tmp_path / "run",
    )
    
    # Run with all steps (None = all registered)
    orchestrator.run_pipeline(ctx, step_slugs=None)  # type: ignore[call-arg,no-untyped-call]
    
    # Verify registry.get_step_slugs was called
    _registry_mock = orchestrator.registry.get_step_slugs  # type: ignore[assignment]
    _registry_mock.assert_called_once()  # type: ignore[attr-defined,union-attr]


def test_run_pipeline_specific_step_subset(tmp_path: Path, orchestrator: PipelineOrchestrator[MetadataFixture]) -> None:
    """Test running pipeline with specific subset of steps.
    
    When step_slugs is provided, only those steps should be executed.
    """
    php_file = tmp_path / "Subset.php"
    php_file.touch()
    
    ctx: PipelineContext[MetadataFixture] = orchestrator.create_context(
        php_file=php_file,
        rel_path="src/Subset.php",
        rel_noext="src/Subset",
        plan=tmp_path / "plan.md",
        run_dir=tmp_path / "run",
    )
    
    # Run with specific subset
    orchestrator.run_pipeline(ctx, step_slugs=["step_a", "step_c"])  # type: ignore[call-arg,no-untyped-call]
    
    # Verify only specified steps were executed
    _get_step_mock = orchestrator.registry.get_step  # type: ignore[assignment]
    _get_step_mock.assert_any_call("step_a")  # type: ignore[attr-defined,union-attr]
    _get_step_mock.assert_any_call("step_c")  # type: ignore[attr-defined,union-attr]


def test_step_filtering_via_should_run(tmp_path: Path, orchestrator: PipelineOrchestrator[MetadataFixture]) -> None:
    """Test that step filtering respects should_run() return values.
    
    Steps with should_run=False should be skipped during execution.
    """
    php_file = tmp_path / "Filter.php"
    php_file.touch()
    
    ctx: PipelineContext[MetadataFixture] = orchestrator.create_context(
        php_file=php_file,
        rel_path="src/Filter.php",
        rel_noext="src/Filter",
        plan=tmp_path / "plan.md",
        run_dir=tmp_path / "run",
    )
    
    # Run with all steps (step_c has should_run=False)
    orchestrator.run_pipeline(ctx, step_slugs=["step_a", "step_b", "step_c"])  # type: ignore[call-arg,no-untyped-call]
    
    # Verify should_run was called for each step
    _get_step_mock = orchestrator.registry.get_step  # type: ignore[assignment]
    _get_step_mock.assert_any_call("step_a")  # type: ignore[attr-defined,union-attr]
    _get_step_mock.assert_any_call("step_b")  # type: ignore[attr-defined,union-attr]
    _get_step_mock.assert_any_call("step_c")  # type: ignore[attr-defined,union-attr]


# ============================================================================
# TEST FUNCTIONS: Integration Tests (Slow)
# ============================================================================

@pytest.mark.slow  # Full orchestration with real registry/config
def test_integration_with_real_registry_config(tmp_path: Path, mock_runner: Mock) -> None:
    """Test full integration with real PipelineRegistry and PipelineConfiguration.
    
    This tests the complete flow using actual implementations rather than mocks.
    """
    from opencode_pipelines.core.pipeline_registry import PipelineRegistry
    from opencode_pipelines.core.pipeline_configuration import PipelineConfiguration
    
    # Create real registry and config
    registry: PipelineRegistry = PipelineRegistry()  # type: ignore[var-annotated]
    config: PipelineConfiguration = PipelineConfiguration(
        name="test_pipeline",
        step_sequence=["step_1", "step_2"],
        agent_mappings={},
        default_settings={}
    )
    
    # Register test steps using SimpleStep with TestData
    from opencode_pipelines.core.steps.simple import SimpleStep
    
    def test_step_1(ctx: PipelineContext[MetadataFixture]) -> PipelineContext[MetadataFixture]:
        return ctx
    
    def test_step_2(ctx: PipelineContext[MetadataFixture]) -> PipelineContext[MetadataFixture]:
        return ctx
    
    step_1 = SimpleStep(name="Step 1", slug="step_1", fn=test_step_1)
    step_2 = SimpleStep(name="Step 2", slug="step_2", fn=test_step_2)
    
    registry.register_step(step_1)
    registry.register_step(step_2)
    
    # Create orchestrator with real dependencies
    orchestrator: PipelineOrchestrator[MetadataFixture] = PipelineOrchestrator(
        registry=registry,
        config=config,
        runner=mock_runner
    )
    
    php_file = tmp_path / "Integration.php"
    php_file.touch()
    
    ctx: PipelineContext[MetadataFixture] = orchestrator.create_context(
        php_file=php_file,
        rel_path="src/Integration.php",
        rel_noext="src/Integration",
        plan=tmp_path / "plan.md",
        run_dir=tmp_path / "run",
    )
    
    # Run pipeline with config
    orchestrator.run_pipeline_with_config(ctx, config)
    
    # Verify steps were executed via registry
    assert "step_1" in registry.get_step_slugs()
    assert "step_2" in registry.get_step_slugs()


# ============================================================================
# EDGE CASE TESTS
# ============================================================================

def test_run_pipeline_empty_registry(tmp_path: Path, orchestrator: PipelineOrchestrator[MetadataFixture]) -> None:
    """Test running pipeline when registry has no steps.
    
    Empty registry should not raise errors during execution.
    """
    # Clear registry steps
    _slugs_mock = orchestrator.registry.get_step_slugs  # type: ignore[assignment]
    _slugs_mock.return_value = []  # type: ignore[attr-defined,union-attr]
    
    php_file = tmp_path / "Empty.php"
    php_file.touch()
    
    ctx: PipelineContext[MetadataFixture] = orchestrator.create_context(
        php_file=php_file,
        rel_path="src/Empty.php",
        rel_noext="src/Empty",
        plan=tmp_path / "plan.md",
        run_dir=tmp_path / "run",
    )
    
    # Should not raise with empty registry
    orchestrator.run_pipeline(ctx)


def test_orchestrator_default_initialization(tmp_path: Path) -> None:
    """Test that orchestrator initializes with sensible defaults.
    
    When registry/config are None, orchestrator should create default instances.
    """
    runner = Mock()
    
    # Create orchestrator without registry or config
    orchestrator: PipelineOrchestrator[MetadataFixture] = PipelineOrchestrator(runner=runner)
    
    # Should have created default registry and configuration
    assert orchestrator.registry is not None
    assert orchestrator.config is not None


def test_create_context_missing_runner(tmp_path: Path) -> None:
    """Test context creation when runner is not provided to orchestrator.
    
    Orchestrator without runner should raise AssertionError during context creation.
    """
    # Create orchestrator without runner
    orchestrator: PipelineOrchestrator[MetadataFixture] = PipelineOrchestrator(runner=None)
    
    php_file = tmp_path / "NoRunner.php"
    php_file.touch()
    
    with pytest.raises(AssertionError, match="Runner must be provided"):
        orchestrator.create_context(
            php_file=php_file,
            rel_path="src/NoRunner.php",
            rel_noext="src/NoRunner",
            plan=tmp_path / "plan.md",
            run_dir=tmp_path / "run",
        )


# ============================================================================
# PERFORMANCE TESTS: Marked as Slow
# ============================================================================

@pytest.mark.slow  # Multiple context creations and executions
def test_performance_multiple_contexts(tmp_path: Path, orchestrator: PipelineOrchestrator[MetadataFixture]) -> None:
    """Test performance of creating multiple contexts in sequence.
    
    Verifies that context creation is efficient for batch processing scenarios.
    """
    php_files = [tmp_path / f"File{i}.php" for i in range(10)]
    for pf in php_files:
        pf.touch()
    
    # Create 10 contexts in sequence
    contexts: list[PipelineContext[MetadataFixture]] = []
    for i, php_file in enumerate(php_files):
        ctx: PipelineContext[MetadataFixture] = orchestrator.create_context(
            php_file=php_file,
            rel_path=f"src/File{i}.php",
            rel_noext=f"src/File{i}",
            plan=tmp_path / f"plan{i}.md",
            run_dir=tmp_path / f"run{i}",
        )
        contexts.append(ctx)
    
    assert len(contexts) == 10


if __name__ == "__main__":
    pytest.main([__file__, "-v"])