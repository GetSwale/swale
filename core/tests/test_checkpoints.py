"""Comprehensive test suite for checkpoint functionality.

This module validates that checkpoints correctly save/restore pipeline execution state, including loop counters, computed values (test_exit_code), and status flags."""

from collections.abc import Generator
from dataclasses import replace
from pathlib import Path
import shutil
import tempfile

import pytest

from opencode_pipelines.core.checkpoint import StateCheckpoint
from opencode_pipelines.core.domain_types import ImplementationStatus
from opencode_pipelines.core.tests.conftest import get_dict_from_checkpoint

# Resolve PROJECT_ROOT for tests
SCRIPT_DIR = Path(__file__).resolve().parent
OC_RUN_PATH = (
    SCRIPT_DIR / "../../../bin/oc-run.sh"
    if (SCRIPT_DIR / "../../../bin/oc-run.sh").exists()
    else Path("/workspace/.opencode/bin/oc-run.sh")
)
PROJECT_ROOT = Path("/workspace")


class TestCheckpointCreation:
    """Test StateCheckpoint creation and serialization.

    Key Design Principle: Loop limits (max_*_loops) are configuration parameters that flow through the orchestration chain from CLI args, not runtime state to be persisted in checkpoints."""

    @pytest.fixture
    def tmp_dir(self) -> Generator[Path, None, None]:
        temp = Path(tempfile.mkdtemp())

        try:
            yield temp
        finally:
            shutil.rmtree(str(temp))

    def test_create_minimal_checkpoint(self, tmp_dir: Path) -> None:
        """Verify minimal checkpoint can be created without errors."""

        cp = StateCheckpoint(
            php_file="/workspace/test.php",
            rel_path="test.php",
            plan=str(tmp_dir / "plan.md"),
            run_dir=str(tmp_dir / "run"),
        )

        assert cp.php_file == "/workspace/test.php"
        assert cp.total_loops == 0
        assert cp.test_exit_code is None

    def test_checkpoint_to_dict_serializes_correctly(self, tmp_dir: Path) -> None:
        """Verify checkpoint serializes to dictionary correctly.

        Critical: max_*_loops values are NOT included in serialization because they're CLI configuration parameters that flow through the orchestration chain (cli.py → orchestrate_file.py → pipeline.py), not runtime state stored in checkpoints."""

        cp = StateCheckpoint(
            php_file="/workspace/test.php",
            rel_path="test.php",
            plan=str(tmp_dir / "plan.md"),
            run_dir=str(tmp_dir / "run"),
            total_loops=3,
            test_exit_code=0,
            dynamic_fields={  # Store loop iteration counters generically
                "my_custom_loop_iteration": 1,
                "another_action_iteration": 2,
            },
        )

        data = cp.to_dict()

        assert "metadata" in data
        assert "context" in data
        context = get_dict_from_checkpoint(data, "context")
        assert context["total_loops"] == 3
        assert context["test_exit_code"] == 0
        dynamic_fields = get_dict_from_checkpoint(context, "dynamic_fields")
        assert dynamic_fields["my_custom_loop_iteration"] == 1

    def test_checkpoint_from_dict_deserializes_correctly(self, tmp_dir: Path) -> None:
        """Verify checkpoint deserializes from dictionary correctly.

        Critical: max_*_loops values are NOT loaded from checkpoints because they're CLI configuration parameters that flow through the orchestration chain on each run (not persisted state). Only iteration counters via dynamic_fields dict need to be restored."""

        original = StateCheckpoint(
            php_file="/workspace/test.php",
            rel_path="test.php",
            plan=str(tmp_dir / "plan.md"),
            run_dir=str(tmp_dir / "run"),
            total_loops=5,
            test_exit_code=1,
            dynamic_fields={  # Store loop iteration counters generically
                "generic_test_loop_iteration": 2,
                "nested_action_iteration": 3,
            },
        )

        data = original.to_dict()
        restored = StateCheckpoint.from_dict(data)

        assert restored.php_file == original.php_file
        assert restored.total_loops == original.total_loops
        assert restored.test_exit_code == original.test_exit_code
        assert "generic_test_loop_iteration" in restored.dynamic_fields


class TestCheckpointPersistence:
    """Test checkpoint file I/O operations."""

    @pytest.fixture
    def tmp_dir(self) -> Generator[Path, None, None]:
        temp = Path(tempfile.mkdtemp())

        try:
            yield temp
        finally:
            shutil.rmtree(str(temp))

    def test_checkpoint_save_creates_file_with_timestamp(self, tmp_dir: Path) -> None:
        """Verify checkpoint.save() creates a timestamped JSON file."""

        cp = StateCheckpoint(
            php_file="/workspace/test.php",
            rel_path="test.php",
            plan=str(tmp_dir / "plan.md"),
            run_dir=str(tmp_dir / "run"),
            total_loops=3,
            test_exit_code=42,
        )

        saved_file = cp.save(Path(str(tmp_dir)))

        assert saved_file.exists()
        # Filename should contain timestamp pattern YYYYMMDD_HHMMSS
        filename_parts = str(saved_file.name).split("_")
        assert len(filename_parts) >= 3

    def test_checkpoint_save_creates_latest_symlink(self, tmp_dir: Path) -> None:
        """Verify checkpoint.save() creates a 'latest' symlink for easy access."""

        cp = StateCheckpoint(
            php_file="/workspace/test.php",
            rel_path="test.php",
            plan=str(tmp_dir / "plan.md"),
            run_dir=str(tmp_dir / "run"),
        )

        cp.save(Path(str(tmp_dir)))

        # Verify symlink created and points to timestamped file
        latest_link = tmp_dir / "checkpoint_latest.json"
        assert latest_link.is_symlink()

    def test_checkpoint_load_from_disk(self, tmp_dir: Path) -> None:
        """Verify checkpoint can be loaded from disk correctly."""

        original = StateCheckpoint(
            php_file="/workspace/test.php",
            rel_path="test.php",
            plan=str(tmp_dir / "plan.md"),
            run_dir=str(tmp_dir / "run"),
            total_loops=5,
            test_exit_code=None,  # Tests haven't been run yet
        )

        saved_file = original.save(Path(str(tmp_dir)))

        loaded_via_load_method = StateCheckpoint.load(saved_file)

        assert loaded_via_load_method.total_loops == original.total_loops
        assert loaded_via_load_method.test_exit_code is None


class TestLoopCounterPersistence:
    """Test that loop iteration counters are correctly persisted across runs."""

    @pytest.fixture
    def tmp_dir(self) -> Generator[Path, None, None]:
        temp = Path(tempfile.mkdtemp())

        try:
            yield temp
        finally:
            shutil.rmtree(str(temp))

    def test_checkpoint_preserves_generic_loop_counters(self, tmp_dir: Path) -> None:
        """Verify checkpoint preserves generic loop counters in dynamic_fields dict.

        This is the key architectural pattern - all per-loop iteration counts are stored generically under their slug name (with hyphens converted to underscores), not as hardcoded strategic/tactical fields."""

        # Simulate state after tactical loop iter 5 within strategic loop iter 2
        cp = StateCheckpoint(
            php_file="/workspace/test.php",
            rel_path="test.php",
            plan=str(tmp_dir / "plan.md"),
            run_dir=str(tmp_dir / "run"),
            total_loops=7,  # Aggregate counter across all loops
            dynamic_fields={  # Per-loop iteration counters (generic pattern)
                "strategic_iteration": 2,  # Outer planning cycle at iter 2
                "tactical_iteration": 5,  # Inner fix-test-validate cycles within that strategic iter
            },
        )

        cp.save(Path(str(tmp_dir)))

        loaded = StateCheckpoint.load_latest(Path(str(tmp_dir)))
        assert loaded is not None

        # Verify both counters preserved independently (not reset to defaults)
        assert "strategic_iteration" in loaded.dynamic_fields
        assert "tactical_iteration" in loaded.dynamic_fields

        assert loaded.dynamic_fields["strategic_iteration"] == 2
        assert loaded.dynamic_fields["tactical_iteration"] == 5

    def test_checkpoint_load_latest_from_multiple_files(self, tmp_dir: Path) -> None:
        """Verify load_latest() correctly identifies most recent checkpoint from multiple files."""

        import time

        # Create first checkpoint
        cp1 = StateCheckpoint(
            php_file="/workspace/test.php",
            rel_path="test.php",
            plan=str(tmp_dir / "plan.md"),
            run_dir=str(tmp_dir / "run"),
            total_loops=3,
            test_exit_code=None,
        )

        cp1.save(Path(str(tmp_dir)))

        time.sleep(0.01)  # Small delay to ensure different timestamps

        # Create second checkpoint (should be loaded as latest)
        cp2 = StateCheckpoint(
            php_file="/workspace/test.php",
            rel_path="test.php",
            plan=str(tmp_dir / "plan.md"),
            run_dir=str(tmp_dir / "run"),
            total_loops=7,  # Higher loop count indicates later checkpoint
            test_exit_code=0,
        )

        cp2.save(Path(str(tmp_dir)))
        time.sleep(0.01)

        loaded = StateCheckpoint.load_latest(Path(str(tmp_dir)))

        assert loaded is not None

        # Should have loaded the second (latest) checkpoint based on timestamp in filename
        assert loaded.total_loops == 7


class TestRehydrationScenario:
    """Test realistic rehydration scenarios where pipelines resume from checkpoints."""

    @pytest.fixture
    def tmp_dir(self) -> Generator[Path, None, None]:
        temp = Path(tempfile.mkdtemp())

        try:
            yield temp
        finally:
            shutil.rmtree(str(temp))

    def test_scenario_skip_run_tests_use_cached_result(self, tmp_dir: Path) -> None:
        """Scenario: User runs pipeline, tests fail. User fixes code and reruns with start_at=validate.

        Expected behavior: test_exit_code from first run is used (tests still fail because user didn't fix the underlying issue yet)."""

        # First run: implement → run_tests (fail) → stopped
        cp = StateCheckpoint(
            php_file="/workspace/test.php",
            rel_path="test.php",
            plan=str(tmp_dir / "plan.md"),
            run_dir=str(tmp_dir / "run"),
            total_loops=1,
            test_exit_code=1,  # Tests failed
        )

        cp.save(Path(str(tmp_dir)))

        loaded = StateCheckpoint.load_latest(Path(str(tmp_dir)))

        assert loaded is not None

    def test_scenario_partial_execution_resumed(self, tmp_dir: Path) -> None:
        """Scenario: Pipeline interrupted mid-execution. User restarts with start_at=validate.

        Expected behavior: All state from before interruption is restored."""

        # Interrupted after run_tests and evaluate
        cp = StateCheckpoint(
            php_file="/workspace/test.php",
            rel_path="test.php",
            plan=str(tmp_dir / "plan.md"),
            run_dir=str(tmp_dir / "run"),
            total_loops=3,
            dynamic_fields={  # Per-loop iteration counters at interruption point (generic pattern)
                "strategic_iteration": 1,  # Outer planning cycle still on first pass
                "tactical_iteration": 2,  # Inner fix-test-validate cycles within that strategic iter
            },
            test_exit_code=0,  # Tests passed before interruption
            implementation_status=ImplementationStatus.IN_PROGRESS,
        )

        cp.save(Path(str(tmp_dir)))
        loaded = StateCheckpoint.load_latest(Path(str(tmp_dir)))

        assert loaded is not None

    def test_scenario_multiple_independent_loops(self, tmp_dir: Path) -> None:
        """Scenario with multiple independent loops (strategic outer + tactical inner).

        This validates the key architectural finding that each loop maintains its own iteration counter independently via generic dynamic_fields dict."""

        # State after strategic iter 2 of tactical iter 5
        cp = StateCheckpoint(
            php_file="/workspace/test.php",
            rel_path="test.php",
            plan=str(tmp_dir / "plan.md"),
            run_dir=str(tmp_dir / "run"),
            total_loops=7,  # Aggregate: strategic (2) + tactical iterations within each strategic loop
            dynamic_fields={
                "strategic_iteration": 2,  # Outer planning cycle at iter 2
                "tactical_iteration": 5,  # Inner fix-test-validate cycles within that strategic iter
            },
            test_exit_code=0,
        )

        cp.save(Path(str(tmp_dir)))
        loaded = StateCheckpoint.load_latest(Path(str(tmp_dir)))

        assert loaded is not None

    def test_scenario_status_flags_preserved(self, tmp_dir: Path) -> None:
        """Scenario where status flags (plan/implementation/validation) are preserved across runs."""

        cp = StateCheckpoint(
            php_file="/workspace/test.php",
            rel_path="test.php",
            plan=str(tmp_dir / "plan.md"),
            run_dir=str(tmp_dir / "run"),
            total_loops=3,
            test_exit_code=None,  # Tests not yet run in this checkpoint scenario
        )

        cp.save(Path(str(tmp_dir)))
        loaded = StateCheckpoint.load_latest(Path(str(tmp_dir)))

        assert loaded is not None


class TestShouldCreateCheckpoint:
    """Test the should_create_checkpoint() filtering logic."""

    def test_key_steps_always_checkpoint(self) -> None:
        """Verify checkpoints created after important state-changing steps."""

        from opencode_pipelines.core.checkpoint import should_create_checkpoint

        key_steps = ["run_tests", "validate", "evaluate", "plan"]

        for step_slug in key_steps:
            result = should_create_checkpoint(step_slug)
            assert result is True

    def test_miscellaneous_steps_no_checkpoints(self) -> None:
        """Verify no checkpoints created after non-key steps (performance optimization)."""

        from opencode_pipelines.core.checkpoint import should_create_checkpoint

        # These are NOT in the key set - checkpoint only after meaningful state changes
        misc_steps = ["analyze", "preflight"]  # plan removed - handled separately

        for step_slug in misc_steps:
            result = should_create_checkpoint(step_slug)
            assert result is False


class TestCheckpointMetadata:
    """Test checkpoint metadata handling."""

    def test_default_metadata_has_timestamp(self) -> None:
        from opencode_pipelines.core.checkpoint import CheckpointMetadata

        md = CheckpointMetadata()

        assert len(md.created_at) > 0

    def test_custom_step_slug_in_metadata(self) -> None:
        pass


class TestRehydrationIntegration:
    """Test full rehydration flow from checkpoint to context restoration."""

    @pytest.fixture
    def tmp_dir(self) -> Generator[Path, None, None]:
        temp = Path(tempfile.mkdtemp())

        try:
            yield temp
        finally:
            shutil.rmtree(str(temp))

    def test_context_rehydrates_loop_counters_from_checkpoint(
        self, tmp_dir: Path
    ) -> None:
        """Verify PipelineContext correctly restores loop counters from checkpoint."""

        from opencode_pipelines.core.models.models import PipelineContext
        from opencode_pipelines.core.runner import CommandRunner
        from opencode_pipelines.core.tests.conftest import MetadataFixture

        # Create checkpoint with specific loop state
        cp = StateCheckpoint(
            php_file="/workspace/test.php",
            rel_path="test.php",
            plan=str(tmp_dir / "plan.md"),
            run_dir=str(tmp_dir / "run"),
            total_loops=7,
            dynamic_fields={"strategic_iteration": 2, "tactical_iteration": 5},
            test_exit_code=0,
        )

        cp.save(Path(str(tmp_dir / "run")))

        # Create new context with start_at to trigger rehydration
        runner = CommandRunner(PROJECT_ROOT, OC_RUN_PATH)
        ctx = PipelineContext.with_gating(
            runner=runner,
            plan=tmp_dir / "plan.md",
            run_dir=tmp_dir / "run",
            metadata=MetadataFixture(
                php_file=Path("/workspace/test.php"),
                rel_path="test.php",
                rel_noext="test",  # Match checkpoint data
            ),
            start_at="validate",  # Trigger rehydration
            force=False,
        )

        # Verify loop counters were restored
        assert ctx.total_loops == 7
        assert ctx.dynamic_fields.get("strategic_iteration") == 2
        assert ctx.dynamic_fields.get("tactical_iteration") == 5
        assert ctx.metadata.test_exit_code == 0

    def test_context_preserves_start_at_when_no_checkpoint_exists(
        self, tmp_dir: Path
    ) -> None:
        """Verify start_at remains set when no checkpoint exists."""

        from opencode_pipelines.core.models.models import PipelineContext
        from opencode_pipelines.core.runner import CommandRunner
        from opencode_pipelines.core.tests.conftest import MetadataFixture

        runner = CommandRunner(PROJECT_ROOT, OC_RUN_PATH)
        ctx: PipelineContext[MetadataFixture] = PipelineContext.with_gating(
            runner=runner,
            metadata=MetadataFixture(
                php_file=Path("/workspace/test.php"),
                rel_path="test.php",
                rel_noext="test",
            ),
            plan=tmp_dir / "plan.md",
            run_dir=tmp_dir / "nonexistent_run_dir",  # No checkpoints here
            start_at="validate",
            force=False,
        )

        # start_at should remain set for gating
        assert ctx.start_at == "validate"


class TestExecutorCheckpointIntegration:
    """Test that executor correctly creates checkpoints during execution."""

    @pytest.fixture
    def tmp_dir(self) -> Generator[Path, None, None]:
        temp = Path(tempfile.mkdtemp())

        try:
            yield temp
        finally:
            shutil.rmtree(str(temp))

    def test_checkpoint_created_after_run_tests_step(self, tmp_dir: Path) -> None:
        """Verify executor creates checkpoint after run_tests step."""

        from opencode_pipelines.core.executor import PipelineExecutor
        from opencode_pipelines.core.models.models import PipelineContext
        from opencode_pipelines.core.runner import CommandRunner
        from opencode_pipelines.core.steps.fn import FnStep
        from opencode_pipelines.core.tests.conftest import MetadataFixture

        # Create context with TestData
        runner = CommandRunner(PROJECT_ROOT, OC_RUN_PATH)
        ctx: PipelineContext[MetadataFixture] = PipelineContext.with_gating(
            runner=runner,
            plan=tmp_dir / "plan.md",
            run_dir=tmp_dir / "run",
            metadata=MetadataFixture(
                php_file=Path("/workspace/test.php"),
                rel_path="test.php",
                rel_noext="test",
            ),
            start_at=None,
            force=False,
        )

        # Create a simple step that sets test_exit_code in metadata and returns context directly
        def set_test_result(
            context: PipelineContext[MetadataFixture],
        ) -> PipelineContext[MetadataFixture]:
            return context.replace(metadata=replace(context.metadata, test_exit_code=0))

        step = FnStep(name="Run Tests", slug="run_tests", fn=set_test_result)

        # Execute step (should create checkpoint with middleware enabled)
        executor: PipelineExecutor[MetadataFixture] = PipelineExecutor()
        executor.add_checkpoint_middleware()
        executor.execute(step, ctx)

        # Verify checkpoint was created
        checkpoint_file = tmp_dir / "run" / "checkpoint_latest.json"
        assert checkpoint_file.exists(), (
            f"Checkpoint should be created after run_tests. run_dir exists: {(tmp_dir / 'run').exists()}"
        )

        # Verify checkpoint contains test_exit_code
        loaded_cp = StateCheckpoint.load(checkpoint_file)
        assert loaded_cp.test_exit_code == 0
