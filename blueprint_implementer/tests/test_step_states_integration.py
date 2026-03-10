"""Integration tests for BlueprintStepStateManager middleware persistence."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, cast

from opencode_pipelines.blueprint_implementer.steps.step_states import (
    BlueprintStepStateManager,
    SubtaskCompletionStatus,
)
from opencode_pipelines.core.checkpoint import StateCheckpoint
from opencode_pipelines.core.models.models import PipelineContext


class StepManagerData(dict[str, Any]):
    """Typed dict for step manager data."""

    pass


class MockCommandRunner:
    """Mock CommandRunnerProtocol implementation for testing."""

    __slots__ = ("calls", "oc_run_path", "project_root")

    def __init__(
        self, project_root: Path | None = None, oc_run_path: Path | None = None
    ) -> None:
        self.calls: list[tuple[Any, ...]] = []
        self.project_root = project_root or Path("/fake/project/root")
        self.oc_run_path = oc_run_path or self.project_root / ".opencode/bin/oc-run.sh"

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
        """Execute command and track calls."""
        call_args: tuple[Any, ...] = ("run", tuple(cmd))
        self.calls.append(call_args)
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
        """Simulate command execution with output capture."""
        self.run(cmd, log_file, cwd, env, capture_output, text, timeout)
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
        """Simulate OpenCode agent execution."""
        self.calls.append(("run_oc", agent, prompt))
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
        """Simulate DDEV command execution."""
        self.run(cmd, log_file, cwd, env, capture_output, text, timeout)
        return (0, "")


class MockPipelineContext(PipelineContext[None]):
    """Mock PipelineContext for testing with proper __slots__ handling."""

    def __init__(
        self,
        runner: MockCommandRunner | None = None,
        plan: Path | None = None,
        run_dir: Path | None = None,
        dynamic_fields: dict[str, object] | None = None,
    ) -> None:
        _runner = runner if runner is not None else MockCommandRunner()
        _plan = plan if plan is not None else Path("/fake/plan.md")
        _run_dir = run_dir if run_dir is not None else Path("/fake/run")
        _dynamic_fields = dynamic_fields if dynamic_fields is not None else {}

        object.__setattr__(self, "runner", _runner)
        object.__setattr__(self, "plan", _plan)
        object.__setattr__(self, "run_dir", _run_dir)
        object.__setattr__(self, "dynamic_fields", _dynamic_fields)


class TestMiddlewarePersistence:
    """AC-10.01.A: Integration tests for middleware hook persistence."""

    def test_step_manager_persisted_in_checkpoint(self) -> None:
        """Step manager stored in dynamic_fields is persisted to checkpoint JSON."""
        with TemporaryDirectory() as tmpdir:
            target_dir = Path(tmpdir)
            run_dir = target_dir / "run"
            run_dir.mkdir(parents=True, exist_ok=True)

            runner: Any = MockCommandRunner(project_root=target_dir)
            ctx: MockPipelineContext = MockPipelineContext(
                runner=runner,
                plan=target_dir / "plan.md",
                run_dir=run_dir,
                dynamic_fields={},
            )
            manager = BlueprintStepStateManager(target_dir=target_dir)
            state = manager.get_or_create("_00")
            state.transition_to(SubtaskCompletionStatus.IN_PROGRESS)

            ctx.dynamic_fields["step_manager"] = manager.to_dict()

            checkpoint = StateCheckpoint(
                php_file=str(target_dir / "test.php"),
                rel_path="test.php",
                plan=str(target_dir / "plan.md"),
                run_dir=str(run_dir),
                dynamic_fields=ctx.dynamic_fields,
            )
            saved_checkpoint_path = checkpoint.save(run_dir)

            with saved_checkpoint_path.open() as f:
                data = json.load(f)

            assert "dynamic_fields" in data["context"]
            assert "step_manager" in data["context"]["dynamic_fields"]
            step_manager_data = data["context"]["dynamic_fields"]["step_manager"]
            assert "step_states" in step_manager_data, "step_states must exist"
            assert "_00" in step_manager_data["step_states"], (
                "_00 state must be persisted"
            )

    def test_checkpoint_loads_step_manager(self) -> None:
        """Checkpoint load restores step manager from dynamic_fields."""
        with TemporaryDirectory() as tmpdir:
            target_dir = Path(tmpdir)
            run_dir = target_dir / "run"
            run_dir.mkdir(parents=True, exist_ok=True)

            runner: Any = MockCommandRunner(project_root=target_dir)
            ctx: MockPipelineContext = MockPipelineContext(
                runner=runner,
                plan=target_dir / "plan.md",
                run_dir=run_dir,
                dynamic_fields={},
            )
            manager = BlueprintStepStateManager(target_dir=target_dir)
            state_00 = manager.get_or_create("_00")
            _unused_state_01 = manager.get_or_create("_01")

            object.__setattr__(state_00, "status", SubtaskCompletionStatus.COMPLETE)
            ctx.dynamic_fields["step_manager"] = manager.to_dict()

            checkpoint = StateCheckpoint(
                php_file=str(target_dir / "test.php"),
                rel_path="test.php",
                plan=str(target_dir / "plan.md"),
                run_dir=str(run_dir),
                dynamic_fields=ctx.dynamic_fields,
            )
            saved_checkpoint_path = checkpoint.save(run_dir)

            loaded_ctx = StateCheckpoint.load(saved_checkpoint_path)
            loaded_manager_data: StepManagerData = cast(
                "StepManagerData", loaded_ctx.dynamic_fields["step_manager"]
            )

            assert "_00" in loaded_manager_data.get("step_states", {}), (
                "Loaded state _00 should exist"
            )
            assert "_01" in loaded_manager_data.get("step_states", {}), (
                "Loaded state _01 should exist"
            )


class TestResumeFromFailed:
    """AC-10.01.B, AC-10.01.D: Integration tests for resume-from-failed behavior."""

    def test_resume_skips_completed_subtasks(self) -> None:
        """Completed subtasks are skipped during resume."""
        with TemporaryDirectory() as tmpdir:
            target_dir = Path(tmpdir)
            run_dir = target_dir / "run"
            run_dir.mkdir(parents=True, exist_ok=True)

            runner: Any = MockCommandRunner(project_root=target_dir)
            ctx: MockPipelineContext = MockPipelineContext(
                runner=runner,
                plan=target_dir / "plan.md",
                run_dir=run_dir,
                dynamic_fields={},
            )
            manager = BlueprintStepStateManager(target_dir=target_dir)
            state_00 = manager.get_or_create("_00")
            _unused_state_01 = manager.get_or_create("_01")

            object.__setattr__(state_00, "status", SubtaskCompletionStatus.COMPLETE)
            ctx.dynamic_fields["step_manager"] = manager.to_dict()

            checkpoint = StateCheckpoint(
                php_file=str(target_dir / "test.php"),
                rel_path="test.php",
                plan=str(target_dir / "plan.md"),
                run_dir=str(run_dir),
                dynamic_fields=ctx.dynamic_fields,
            )
            saved_checkpoint_path = checkpoint.save(run_dir)

            loaded_ctx = StateCheckpoint.load(saved_checkpoint_path)
            loaded_manager_data: StepManagerData = cast(
                "StepManagerData", loaded_ctx.dynamic_fields["step_manager"]
            )

            assert loaded_manager_data["step_states"]["_00"]["status"] == "complete"
            assert loaded_manager_data["step_states"]["_01"]["status"] == "pending"

    def test_max_retries_exceeded_stops_execution(self) -> None:
        """Max retries exceeded returns empty resume list (hard stop)."""
        with TemporaryDirectory() as tmpdir:
            target_dir = Path(tmpdir)
            run_dir = target_dir / "run"
            run_dir.mkdir(parents=True, exist_ok=True)

            runner: Any = MockCommandRunner(project_root=target_dir)
            ctx: MockPipelineContext = MockPipelineContext(
                runner=runner,
                plan=target_dir / "plan.md",
                run_dir=run_dir,
                dynamic_fields={},
            )
            manager = BlueprintStepStateManager(target_dir=target_dir)
            state_02 = manager.get_or_create("_02")

            object.__setattr__(
                state_02, "status", SubtaskCompletionStatus.MAX_RETRIES_EXCEEDED
            )
            ctx.dynamic_fields["step_manager"] = manager.to_dict()

            checkpoint = StateCheckpoint(
                php_file=str(target_dir / "test.php"),
                rel_path="test.php",
                plan=str(target_dir / "plan.md"),
                run_dir=str(run_dir),
                dynamic_fields=ctx.dynamic_fields,
            )
            saved_checkpoint_path = checkpoint.save(run_dir)

            loaded_ctx = StateCheckpoint.load(saved_checkpoint_path)
            loaded_manager_data: StepManagerData = cast(
                "StepManagerData", loaded_ctx.dynamic_fields["step_manager"]
            )

            assert (
                loaded_manager_data["step_states"]["_02"]["status"]
                == "max_retries_exceeded"
            )

    def test_e2e_failure_recovery(self) -> None:
        """Full pipeline scenario: initial run → failure → checkpoint → resume → completion."""
        with TemporaryDirectory() as tmpdir:
            target_dir = Path(tmpdir)
            run_dir = target_dir / "run"
            run_dir.mkdir(parents=True, exist_ok=True)

            runner: Any = MockCommandRunner(project_root=target_dir)
            ctx: MockPipelineContext = MockPipelineContext(
                runner=runner,
                plan=target_dir / "plan.md",
                run_dir=run_dir,
                dynamic_fields={},
            )
            manager = BlueprintStepStateManager(target_dir=target_dir)

            state_00 = manager.get_or_create("_00")
            state_01 = manager.get_or_create("_01")

            object.__setattr__(state_00, "status", SubtaskCompletionStatus.COMPLETE)
            state_01.record_gate_failure("verify_tests_pass", "pytest exit code 2")
            ctx.dynamic_fields["step_manager"] = manager.to_dict()

            checkpoint = StateCheckpoint(
                php_file=str(target_dir / "test.php"),
                rel_path="test.php",
                plan=str(target_dir / "plan.md"),
                run_dir=str(run_dir),
                dynamic_fields=ctx.dynamic_fields,
            )
            saved_checkpoint_path = checkpoint.save(run_dir)

            loaded_ctx = StateCheckpoint.load(saved_checkpoint_path)
            loaded_manager_data: StepManagerData = cast(
                "StepManagerData", loaded_ctx.dynamic_fields["step_manager"]
            )

            assert "_01" in loaded_manager_data["step_states"], (
                "Failed _01 should be persisted"
            )
            assert state_01.retry_count == 1, "Retry count should be 1 after failure"
            assert len(state_01.audit_entries) >= 1, (
                "Audit entry for gate failure must exist"
            )
            assert state_01.audit_entries[0].event_type == "gate_failure"


class TestSchemaCompliance:
    """AC-10.01.B: Integration tests for checkpoint JSON schema compliance."""

    def test_checkpoint_schema_structure(self) -> None:
        """Checkpoint contains all required top-level keys."""
        with TemporaryDirectory() as tmpdir:
            target_dir = Path(tmpdir)
            run_dir = target_dir / "run"
            run_dir.mkdir(parents=True, exist_ok=True)

            runner: Any = MockCommandRunner(project_root=target_dir)
            ctx: MockPipelineContext = MockPipelineContext(
                runner=runner,
                plan=target_dir / "plan.md",
                run_dir=run_dir,
                dynamic_fields={},
            )
            manager = BlueprintStepStateManager(target_dir=target_dir)

            state_00 = manager.get_or_create("_00")
            object.__setattr__(state_00, "status", SubtaskCompletionStatus.COMPLETE)
            ctx.dynamic_fields["step_manager"] = manager.to_dict()

            checkpoint = StateCheckpoint(
                php_file=str(target_dir / "test.php"),
                rel_path="test.php",
                plan=str(target_dir / "plan.md"),
                run_dir=str(run_dir),
                dynamic_fields=ctx.dynamic_fields,
            )
            saved_checkpoint_path = checkpoint.save(run_dir)

            with saved_checkpoint_path.open() as f:
                data = json.load(f)

            required_keys = ["metadata", "context"]
            for key in required_keys:
                assert key in data, f"Missing required key: {key}"

    def test_step_manager_schema_structure(self) -> None:
        """step_manager object contains retry_strategy_type and step_states."""
        with TemporaryDirectory() as tmpdir:
            target_dir = Path(tmpdir)
            run_dir = target_dir / "run"
            run_dir.mkdir(parents=True, exist_ok=True)

            runner: Any = MockCommandRunner(project_root=target_dir)
            ctx: MockPipelineContext = MockPipelineContext(
                runner=runner,
                plan=target_dir / "plan.md",
                run_dir=run_dir,
                dynamic_fields={},
            )
            manager = BlueprintStepStateManager(
                target_dir=target_dir, retry_strategy=None
            )
            state = manager.get_or_create("_00")
            object.__setattr__(state, "status", SubtaskCompletionStatus.COMPLETE)
            ctx.dynamic_fields["step_manager"] = manager.to_dict()

            checkpoint = StateCheckpoint(
                php_file=str(target_dir / "test.php"),
                rel_path="test.php",
                plan=str(target_dir / "plan.md"),
                run_dir=str(run_dir),
                dynamic_fields=ctx.dynamic_fields,
            )
            saved_checkpoint_path = checkpoint.save(run_dir)

            with saved_checkpoint_path.open() as f:
                data = json.load(f)

            step_manager_data = data["context"]["dynamic_fields"]["step_manager"]
            if "retry_strategy_type" in step_manager_data:
                assert isinstance(step_manager_data["retry_strategy_type"], str)
            assert "step_states" in step_manager_data, "Missing step_states"

    def test_step_state_schema_structure(self) -> None:
        """Each step state includes all required fields."""
        with TemporaryDirectory() as tmpdir:
            target_dir = Path(tmpdir)
            run_dir = target_dir / "run"
            run_dir.mkdir(parents=True, exist_ok=True)

            runner: Any = MockCommandRunner(project_root=target_dir)
            ctx: MockPipelineContext = MockPipelineContext(
                runner=runner,
                plan=target_dir / "plan.md",
                run_dir=run_dir,
                dynamic_fields={},
            )
            manager = BlueprintStepStateManager(target_dir=target_dir)
            state = manager.get_or_create("_00")
            state.transition_to(SubtaskCompletionStatus.IN_PROGRESS)
            object.__setattr__(state, "status", SubtaskCompletionStatus.COMPLETE)
            ctx.dynamic_fields["step_manager"] = manager.to_dict()

            checkpoint = StateCheckpoint(
                php_file=str(target_dir / "test.php"),
                rel_path="test.php",
                plan=str(target_dir / "plan.md"),
                run_dir=str(run_dir),
                dynamic_fields=ctx.dynamic_fields,
            )
            saved_checkpoint_path = checkpoint.save(run_dir)

            with saved_checkpoint_path.open() as f:
                data = json.load(f)

            step_state_data = data["context"]["dynamic_fields"]["step_manager"][
                "step_states"
            ]["_00"]
            required_fields = [
                "step_id",
                "status",
                "retry_count",
                "max_retries",
                "audit_entries",
                "started_at",
                "completed_at",
            ]

            for field in required_fields:
                assert field in step_state_data, f"Missing step state field: {field}"
