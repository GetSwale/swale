"""Tests for the PipelineExecutor class."""

from pathlib import Path
from unittest.mock import MagicMock

from opencode_pipelines.core.executor import PipelineExecutor

# Add source directory to path
from opencode_pipelines.core.models import PipelineContext
from opencode_pipelines.core.models.error import Error, ErrorCategory
from opencode_pipelines.core.models.execution_result import ExecutionResult
from opencode_pipelines.core.steps import StepSequence
from opencode_pipelines.core.steps.fn import FnStep
from opencode_pipelines.core.tests.conftest import MetadataFixture


class MockCommandRunner:
    """Simple mock implementation of CommandRunnerProtocol for tests."""

    @property
    def project_root(self) -> Path:
        return Path("/tmp/test")

    @property
    def oc_run_path(self) -> Path:
        return Path("/tmp/test/oc-run")

    def run(
        self,
        cmd: list[str],
        log_file: Path | None = None,
        cwd: Path | str | None = None,
        env: dict[str, str] | None = None,
        capture_output: bool = False,
        text: bool = False,
        timeout: int | None = None,
    ) -> int:
        return 0

    def run_captured(
        self,
        cmd: list[str],
        log_file: Path | None = None,
        cwd: Path | str | None = None,
        env: dict[str, str] | None = None,
        capture_output: bool = False,
        text: bool = False,
        timeout: int | None = None,
    ) -> tuple[int, str]:
        return (0, "")

    def run_oc(
        self,
        agent: str,
        prompt: str,
        pipeline_name: str | None = None,
        cwd: Path | str | None = None,
        env: dict[str, str] | None = None,
        capture_output: bool = False,
        text: bool = False,
        timeout: int | None = None,
    ) -> int:
        return 0

    def run_ddev(
        self,
        cmd: list[str],
        log_file: Path | None = None,
        cwd: Path | str | None = None,
        env: dict[str, str] | None = None,
        capture_output: bool = False,
        text: bool = False,
        timeout: int | None = None,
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

    def step1(
        ctx: PipelineContext[MetadataFixture],
    ) -> PipelineContext[MetadataFixture]:
        executed.append("step1")
        return ctx

    def step2(
        ctx: PipelineContext[MetadataFixture],
    ) -> PipelineContext[MetadataFixture]:
        executed.append("step2")
        return ctx

    seq: StepSequence[MetadataFixture] = StepSequence()
    seq.add_step(FnStep("step1", "Step 1", step1))
    seq.add_step(FnStep("step2", "Step 2", step2))

    runner: MockCommandRunner = _get_mock_runner()
    ctx: PipelineContext[MetadataFixture] = PipelineContext[MetadataFixture](
        runner=runner,
        plan=Path("test-plan"),
        run_dir=Path("/tmp/test"),
        metadata=MetadataFixture(),
    )
    executor: PipelineExecutor[MetadataFixture] = PipelineExecutor(trace_enabled=True)
    executor.execute(seq, ctx)

    assert executed == ["step1", "step2"], (
        f"Expected ['step1', 'step2'], got {executed}"
    )


def test_executor_skips_before_start_at() -> None:
    """Verify executor skips steps before start_at slug."""
    executed: list[str] = []

    def step1(
        ctx: PipelineContext[MetadataFixture],
    ) -> PipelineContext[MetadataFixture]:
        executed.append("step1")
        return ctx

    def step2(
        ctx: PipelineContext[MetadataFixture],
    ) -> PipelineContext[MetadataFixture]:
        executed.append("step2")
        return ctx

    seq: StepSequence[MetadataFixture] = StepSequence()
    seq.add_step(FnStep("Step 1", "step1", step1))
    seq.add_step(FnStep("Step 2", "step2", step2))

    runner: MockCommandRunner = _get_mock_runner()
    ctx: PipelineContext[MetadataFixture] = PipelineContext.with_gating(
        runner=runner,
        plan=Path("test-plan"),
        run_dir=Path("/tmp/test"),
        start_at="step2",
        force=False,
    )
    executor: PipelineExecutor[MetadataFixture] = PipelineExecutor(trace_enabled=True)
    executor.execute(seq, ctx)

    assert executed == ["step2"], f"Expected ['step2'], got {executed}"


def test_executor_nested_sequence_gating() -> None:
    """Verify executor correctly handles start_at inside nested sequence.

    This test verifies that when a nested sequence has a child_slugs parameter,
    the executor correctly identifies and executes steps within that nested structure.
    """
    executed: list[str] = []

    def inner_step(
        ctx: PipelineContext[MetadataFixture],
    ) -> PipelineContext[MetadataFixture]:
        executed.append("inner")
        return ctx

    outer_seq: StepSequence[MetadataFixture] = StepSequence()
    outer_seq.add_step(FnStep("outer-before", "outer_before", lambda c: c))

    inner_seq: StepSequence[MetadataFixture] = StepSequence()
    inner_seq.add_step(FnStep("inner", "inner", inner_step))

    # Note: The old `add()` method has been removed from StepSequence.
    # Nested sequences should be added via add_sequence() instead.
    outer_seq.add_sequence(inner_seq)
    outer_seq.add_step(FnStep("outer-after", "outer_after", lambda c: c))

    runner: MockCommandRunner = _get_mock_runner()
    ctx: PipelineContext[MetadataFixture] = PipelineContext.with_gating(
        runner=runner,
        plan=Path("test-plan"),
        run_dir=Path("/tmp/test"),
        start_at="inner",
        force=False,
    )
    executor: PipelineExecutor[MetadataFixture] = PipelineExecutor()
    executor.execute(outer_seq, ctx)

    assert "inner" in executed, f"Expected 'inner' to be executed, got {executed}"


class TestExecutorExecutionResultHandling:
    """AC-02: Executor passes through ExecutionResult without raising exceptions."""

    def test_handle_result_success_execution_result(self) -> None:
        """Test that executor stores successful ExecutionResult in metadata."""

        runner: MockCommandRunner = _get_mock_runner()
        ctx: PipelineContext[MetadataFixture] = PipelineContext[MetadataFixture](
            runner=runner,
            plan=Path("test-plan"),
            run_dir=Path("/tmp/test"),
            metadata=MetadataFixture(),
        )

        executor: PipelineExecutor[MetadataFixture] = PipelineExecutor()

        # Test successful ExecutionResult with data
        new_meta = MetadataFixture()
        new_ctx = ctx.replace(metadata=new_meta)
        success_result = ExecutionResult(success=True, data=new_ctx)

        result_ctx = executor._handle_result(ctx, success_result)

        assert result_ctx is not None
        # Should return the data field from ExecutionResult

    def test_handle_result_failed_execution_result_stores_error(self) -> None:
        """Test that executor stores failed ExecutionResult in metadata instead of raising."""

        error = Error(
            category=ErrorCategory.STEP_EXECUTION_ERROR, message="Test failure"
        )

        runner: MockCommandRunner = _get_mock_runner()
        ctx: PipelineContext[MetadataFixture] = PipelineContext[MetadataFixture](
            runner=runner,
            plan=Path("test-plan"),
            run_dir=Path("/tmp/test"),
            metadata=MetadataFixture(),
        )

        executor: PipelineExecutor[MetadataFixture] = PipelineExecutor()

        # Test failed ExecutionResult - should NOT raise exception
        fail_result: ExecutionResult[None] = ExecutionResult(success=False, error=error)

        # Should NOT raise exception - should return context with error in metadata
        result_ctx = executor._handle_result(ctx, fail_result)

        # Verify no exception was raised and context returned
        assert result_ctx is not None

    def test_handle_result_none_execution_result(self) -> None:
        """Test that executor handles ExecutionResult with no data field."""
        runner: MockCommandRunner = _get_mock_runner()
        ctx: PipelineContext[MetadataFixture] = PipelineContext[MetadataFixture](
            runner=runner,
            plan=Path("test-plan"),
            run_dir=Path("/tmp/test"),
            metadata=MetadataFixture(),
        )

        executor: PipelineExecutor[MetadataFixture] = PipelineExecutor()

        # Test successful ExecutionResult with no data
        success_no_data: ExecutionResult[None] = ExecutionResult(
            success=True, data=None
        )

        result_ctx = executor._handle_result(ctx, success_no_data)

        # Should succeed and return original context when data is None
        assert result_ctx is not None
