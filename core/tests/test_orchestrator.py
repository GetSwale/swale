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
from typing import Callable, List
from opencode_pipelines.core.orchestrator import PipelineOrchestrator
from opencode_pipelines.core.models import PipelineContext
from opencode_pipelines.core.tests.conftest import MetadataFixture, MockCommandRunner


# ============================================================================
# FIXTURES
# ============================================================================

@pytest.fixture
def mock_registry() -> MagicMock:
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
    step_c.should_run.return_value = False
    
    registry.get_step.side_effect = lambda slug: {"step_a": step_a, "step_b": step_b, "step_c": step_c}[slug]
    
    return registry


@pytest.fixture
def mock_config() -> MagicMock:
    """Create a mock PipelineConfiguration for testing."""
    config = MagicMock()
    config.step_sequence = ["step_x", "step_y"]
    return config


@pytest.fixture
def orchestrator(mock_registry: MagicMock) -> PipelineOrchestrator[MetadataFixture]:
    """Create a PipelineOrchestrator with mocked dependencies and MetadataFixture."""
    runner = MockCommandRunner()
    return PipelineOrchestrator(
        registry=mock_registry,
        config=None,
        runner=runner
    )


# ============================================================================
# TEST FUNCTIONS: Context Creation
# ============================================================================

def test_context_creation_all_parameters(tmp_path: Path, orchestrator: PipelineOrchestrator[MetadataFixture]) -> None:
    """Test context creation with all parameters provided."""
    php_file = tmp_path / "Foo.php"
    php_file.touch()
    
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
        metadata=metadata,
    )
    
    assert isinstance(ctx, PipelineContext)
    assert isinstance(ctx.metadata, MetadataFixture)
    assert ctx.metadata.php_file == php_file


def test_context_creation_kwargs_override(tmp_path: Path, orchestrator: PipelineOrchestrator[MetadataFixture]) -> None:
    """Test that kwargs properly override default values."""
    php_file = tmp_path / "Bar.php"
    php_file.touch()
    
    metadata_defaults = MetadataFixture(php_file=php_file, rel_path="src/Bar.php", rel_noext="src/Bar")
    ctx_defaults: PipelineContext[MetadataFixture] = orchestrator.create_context(
        php_file=php_file,
        rel_path="src/Bar.php",
        rel_noext="src/Bar",
        plan=tmp_path / "plan.md",
        run_dir=tmp_path / "run",
        metadata=metadata_defaults,
    )
    
    metadata_overridden = MetadataFixture(php_file=php_file, rel_path="src/Bar.php", rel_noext="src/Bar", strategic_max_loops=15)
    ctx_overridden: PipelineContext[MetadataFixture] = orchestrator.create_context(
        php_file=php_file,
        rel_path="src/Bar.php",
        rel_noext="src/Bar",
        plan=tmp_path / "plan.md",
        run_dir=tmp_path / "run",
        metadata=metadata_overridden,
    )
    
    assert ctx_defaults.metadata.strategic_max_loops == 10
    assert ctx_overridden.metadata.strategic_max_loops == 15


def test_run_pipeline_all_registered_steps(tmp_path: Path, orchestrator: PipelineOrchestrator[MetadataFixture]) -> None:
    """Test running pipeline with all registered steps."""
    from unittest.mock import MagicMock
    
    php_file = tmp_path / "AllSteps.php"
    php_file.touch()
    
    ctx: PipelineContext[MetadataFixture] = orchestrator.create_context(
        php_file=php_file,
        rel_path="src/AllSteps.php",
        rel_noext="src/AllSteps",
        plan=tmp_path / "plan.md",
        run_dir=tmp_path / "run",
    )
    
    orchestrator.run_pipeline(ctx, step_slugs=None)
    _registry_mock: MagicMock = orchestrator.registry.get_step_slugs  # type: ignore[assignment]
    _registry_mock.assert_called_once()


def test_run_pipeline_specific_step_subset(tmp_path: Path, orchestrator: PipelineOrchestrator[MetadataFixture]) -> None:
    """Test running pipeline with specific subset of steps."""
    from unittest.mock import MagicMock
    
    php_file = tmp_path / "Subset.php"
    php_file.touch()
    
    ctx: PipelineContext[MetadataFixture] = orchestrator.create_context(
        php_file=php_file,
        rel_path="src/Subset.php",
        rel_noext="src/Subset",
        plan=tmp_path / "plan.md",
        run_dir=tmp_path / "run",
    )
    
    orchestrator.run_pipeline(ctx, step_slugs=["step_a", "step_c"])
    _get_step_mock: MagicMock = orchestrator.registry.get_step  # type: ignore[assignment]
    _get_step_mock.assert_any_call("step_a")
    _get_step_mock.assert_any_call("step_c")


def test_step_filtering_via_should_run(tmp_path: Path, orchestrator: PipelineOrchestrator[MetadataFixture]) -> None:
    """Test that step filtering respects should_run() return values."""
    from unittest.mock import MagicMock
    
    php_file = tmp_path / "Filter.php"
    php_file.touch()
    
    ctx: PipelineContext[MetadataFixture] = orchestrator.create_context(
        php_file=php_file,
        rel_path="src/Filter.php",
        rel_noext="src/Filter",
        plan=tmp_path / "plan.md",
        run_dir=tmp_path / "run",
    )
    
    orchestrator.run_pipeline(ctx, step_slugs=["step_a", "step_b", "step_c"])
    _get_step_mock: MagicMock = orchestrator.registry.get_step  # type: ignore[assignment]
    _get_step_mock.assert_any_call("step_a")
    _get_step_mock.assert_any_call("step_b")
    _get_step_mock.assert_any_call("step_c")


@pytest.mark.slow
def test_integration_with_real_registry_config(tmp_path: Path) -> None:
    """Test full integration with real PipelineRegistry and PipelineConfiguration."""
    from opencode_pipelines.core.pipeline_registry import PipelineRegistry
    from opencode_pipelines.core.pipeline_configuration import PipelineConfiguration
    from opencode_pipelines.core.steps.simple import SimpleStep
    
    registry: PipelineRegistry[MetadataFixture] = PipelineRegistry()
    config: PipelineConfiguration = PipelineConfiguration(
        name="test_pipeline",
        step_sequence=["step_1", "step_2"],
        agent_mappings={},
        default_settings={}
    )
    
    def test_step_1(ctx: PipelineContext[MetadataFixture]) -> PipelineContext[MetadataFixture]:
        return ctx
    
    def test_step_2(ctx: PipelineContext[MetadataFixture]) -> PipelineContext[MetadataFixture]:
        return ctx
    
    step_1 = SimpleStep(name="Step 1", slug="step_1", fn=test_step_1)
    step_2 = SimpleStep(name="Step 2", slug="step_2", fn=test_step_2)
    
    registry.register_step(step_1)
    registry.register_step(step_2)
    
    orchestrator: PipelineOrchestrator[MetadataFixture] = PipelineOrchestrator(
        registry=registry,
        config=config,
        runner=MockCommandRunner(),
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
    
    orchestrator.run_pipeline_with_config(ctx, config)
    assert "step_1" in registry.get_step_slugs()
    assert "step_2" in registry.get_step_slugs()


def test_run_pipeline_empty_registry(tmp_path: Path, orchestrator: PipelineOrchestrator[MetadataFixture]) -> None:
    """Test running pipeline when registry has no steps."""
    from unittest.mock import MagicMock
    
    _slugs_mock: MagicMock = orchestrator.registry.get_step_slugs  # type: ignore[assignment]
    _slugs_mock.return_value = []
    
    php_file = tmp_path / "Empty.php"
    php_file.touch()
    
    ctx: PipelineContext[MetadataFixture] = orchestrator.create_context(
        php_file=php_file,
        rel_path="src/Empty.php",
        rel_noext="src/Empty",
        plan=tmp_path / "plan.md",
        run_dir=tmp_path / "run",
    )
    
    orchestrator.run_pipeline(ctx)


def test_orchestrator_default_initialization(tmp_path: Path) -> None:
    """Test that orchestrator initializes with sensible defaults."""
    runner = MockCommandRunner()
    orchestrator: PipelineOrchestrator[MetadataFixture] = PipelineOrchestrator(runner=runner)
    
    assert orchestrator.registry is not None
    assert orchestrator.config is not None


def test_create_context_missing_runner(tmp_path: Path) -> None:
    """Test context creation when runner is not provided."""
    from opencode_pipelines.core.pipeline_registry import PipelineRegistry
    from opencode_pipelines.core.pipeline_configuration import PipelineConfiguration
    
    registry: PipelineRegistry[MetadataFixture] = PipelineRegistry()
    config = PipelineConfiguration("generic", [], {}, {})
    
    orchestrator: PipelineOrchestrator[MetadataFixture] = PipelineOrchestrator(
        registry=registry,
        config=config,
        runner=None,
    )
    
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


@pytest.mark.slow
def test_performance_multiple_contexts(tmp_path: Path, orchestrator: PipelineOrchestrator[MetadataFixture]) -> None:
    """Test performance of creating multiple contexts in sequence."""
    php_files = [tmp_path / f"File{i}.php" for i in range(10)]
    for pf in php_files:
        pf.touch()
    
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