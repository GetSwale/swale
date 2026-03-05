"""Tests for the PipelineExecutor class."""

import os
from dataclasses import replace
from pathlib import Path
from typing import Any, Callable, Optional
from unittest.mock import MagicMock

# Add source directory to path

from opencode_pipelines.core.models import PipelineContext
from opencode_pipelines.core.tests.conftest import MetadataFixture
from opencode_pipelines.core.steps import StepSequence, SimpleStep
from opencode_pipelines.core.exceptions import PipelineStop
from opencode_pipelines.core.executor import PipelineExecutor


class MockCommandRunner:
    """Simple mock implementation of CommandRunnerProtocol for tests."""

    @property
    def project_root(self) -> Path:
        return Path("/tmp/test")

    @property
    def oc_run_path(self) -> Path:
        return Path("/tmp/test/oc-run")

    def run(
        self, cmd: list[str], log_file: Optional[Path] = None, **kwargs: Any
    ) -> int:
        return 0

    def run_captured(
        self, cmd: list[str], log_file: Optional[Path] = None, **kwargs: Any
    ) -> tuple[int, str]:
        return (0, "")

    def run_oc(
        self, agent: str, prompt: str, pipeline_name: Optional[str] = None, **kwargs: Any
    ) -> int:
        return 0

    def run_ddev(
        self, cmd: list[str], log_file: Optional[Path] = None, **kwargs: Any
    ) -> tuple[int, str]:
        return (0, "")


def _get_mock_runner() -> MockCommandRunner:
    """Create a mock command runner for tests.

    Returns:
        A new MockCommandRunner instance with all methods returning safe defaults.
    """
    return MagicMock(spec=MockCommandRunner)


def test_executor_basic_execution() -> None:
    """Test that executor can execute steps without gating."""
    executed: list[str] = []

    def step1(ctx: PipelineContext[Any]) -> PipelineContext[Any]:
        executed.append("step1")
        return ctx

    def step2(ctx: PipelineContext[Any]) -> PipelineContext[Any]:
        executed.append("step2")
        return ctx

    seq: StepSequence[Any] = StepSequence()
    seq.add_step("step1", "Step 1", step1)
    seq.add_step("step2", "Step 2", step2)

    runner: MockCommandRunner = _get_mock_runner()
    ctx: PipelineContext[MetadataFixture] = PipelineContext[MetadataFixture](
        runner=runner,
        plan=Path("test-plan"),
        run_dir=Path("/tmp/test"),
        metadata=MetadataFixture())
    executor: PipelineExecutor[Any] = PipelineExecutor(trace_enabled=True)
    result = executor.execute(seq, ctx)

    assert executed == ["step1", "step2"], f"Expected ['step1', 'step2'], got {executed}"


def test_executor_skips_before_start_at() -> None:
    """Verify executor skips steps before start_at slug."""
    executed: list[str] = []

    def step1(ctx: PipelineContext[Any]) -> PipelineContext[Any]:
        executed.append("step1")
        return ctx

    def step2(ctx: PipelineContext[Any]) -> PipelineContext[Any]:
        executed.append("step2")
        return ctx

    seq: StepSequence[Any] = StepSequence()
    seq.add_step("Step 1", "step1", step1)
    seq.add_step("Step 2", "step2", step2)

    runner: MockCommandRunner = _get_mock_runner()
    ctx: PipelineContext[MetadataFixture] = PipelineContext.with_gating(
        runner=runner,
        plan=Path("test-plan"),
        run_dir=Path("/tmp/test"),
        start_at="step2",
        force=False,
    )
    executor: PipelineExecutor[Any] = PipelineExecutor(trace_enabled=True)
    result = executor.execute(seq, ctx)

    assert executed == ["step2"], f"Expected ['step2'], got {executed}"


def test_executor_nested_sequence_gating() -> None:
    """Verify executor correctly handles start_at inside nested sequence.

    This test verifies that when a nested sequence has a child_slugs parameter,
    the executor correctly identifies and executes steps within that nested structure.
    """
    executed: list[str] = []

    def inner_step(ctx: PipelineContext[Any]) -> PipelineContext[Any]:
        executed.append("inner")
        return ctx

    outer_seq: StepSequence[Any] = StepSequence()
    outer_seq.add_step("outer-before", "outer_before", lambda c: c)

    inner_seq: StepSequence[Any] = StepSequence()
    inner_seq.add_step("inner", "inner", inner_step)

    # Use add() method with proper signature for nested sequences
    outer_seq.add(inner_seq.slug, "Inner Sequence", inner_seq, child_slugs=["inner"])
    outer_seq.add_step("outer-after", "outer_after", lambda c: c)

    runner: MockCommandRunner = _get_mock_runner()
    ctx: PipelineContext[MetadataFixture] = PipelineContext.with_gating(
        runner=runner,
        plan=Path("test-plan"),
        run_dir=Path("/tmp/test"),
        start_at="inner",
        force=False,
    )
    executor: PipelineExecutor[Any] = PipelineExecutor()
    result = executor.execute(outer_seq, ctx)

    assert "inner" in executed, f"Expected 'inner' to be executed, got {executed}"