"""GREEN Phase Tests for BlueprintStepStateManager - All tests should PASS after implementation."""

import pytest
from pathlib import Path
import tempfile


class TestBlueprintStepStateManagerRetryStrategyInheritance:
    """Tests for retry_strategy inheritance from manager to states.
    
    This validates the fix for ST-09 gap #1 where states were not inheriting
    the manager's retry_strategy.
    """

    def test_state_inherits_manager_default_retry_strategy(self) -> None:
        """GREEN: Verify new state inherits manager's default DefaultRetryStrategy."""
        from opencode_pipelines.blueprint_implementer.steps.step_states import (
            BlueprintStepStateManager,
        )
        from opencode_pipelines.core.utils.retry_strategies import (
            DefaultRetryStrategy,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            manager = BlueprintStepStateManager(target_dir=Path(tmpdir))
            state = manager.get_or_create("_00")

            assert isinstance(state.retry_strategy, DefaultRetryStrategy), (
                f"Expected DefaultRetryStrategy, got {type(state.retry_strategy).__name__}"
            )

    def test_state_inherits_manager_custom_retry_strategy(self) -> None:
        """GREEN: Verify new state inherits manager's custom FixedBackoffStrategy."""
        from opencode_pipelines.blueprint_implementer.steps.step_states import (
            BlueprintStepStateManager,
        )
        from opencode_pipelines.core.utils.retry_strategies import (
            FixedBackoffStrategy,
            DefaultRetryStrategy,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            manager = BlueprintStepStateManager(
                target_dir=Path(tmpdir), retry_strategy=FixedBackoffStrategy(fixed_delay=10)
            )
            state = manager.get_or_create("_00")

            assert isinstance(state.retry_strategy, FixedBackoffStrategy), (
                f"Expected FixedBackoffStrategy, got {type(state.retry_strategy).__name__}"
            )
            
            # Verify it's the same instance or at least same type with correct params
            assert state.retry_strategy.fixed_delay == 10

    def test_state_can_override_manager_retry_strategy(self) -> None:
        """GREEN: Verify get_or_create can override manager's strategy for specific state."""
        from opencode_pipelines.blueprint_implementer.steps.step_states import (
            BlueprintStepStateManager,
        )
        from opencode_pipelines.core.utils.retry_strategies import (
            FixedBackoffStrategy,
            NoRetryStrategy,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            manager = BlueprintStepStateManager(
                target_dir=Path(tmpdir), retry_strategy=FixedBackoffStrategy(fixed_delay=10)
            )
            
            # Get state _01 with custom NoRetryStrategy override
            state = manager.get_or_create("_01", retry_strategy=NoRetryStrategy())

            assert isinstance(state.retry_strategy, NoRetryStrategy), (
                f"Expected NoRetryStrategy for _01, got {type(state.retry_strategy).__name__}"
            )
            
            # Verify _00 still has manager's strategy
            state_00 = manager.get_or_create("_00")
            assert isinstance(state_00.retry_strategy, FixedBackoffStrategy), (
                f"Expected FixedBackoffStrategy for _00, got {type(state_00.retry_strategy).__name__}"
            )

    def test_existing_state_not_reassigned_on_second_get_or_create(self) -> None:
        """GREEN: Verify calling get_or_create twice returns same state instance."""
        from opencode_pipelines.blueprint_implementer.steps.step_states import (
            BlueprintStepStateManager,
        )
        from opencode_pipelines.core.utils.retry_strategies import FixedBackoffStrategy

        with tempfile.TemporaryDirectory() as tmpdir:
            manager = BlueprintStepStateManager(
                target_dir=Path(tmpdir), retry_strategy=FixedBackoffStrategy(fixed_delay=15)
            )
            
            # First call creates state with manager's strategy
            state1 = manager.get_or_create("_00")
            assert isinstance(state1.retry_strategy, FixedBackoffStrategy)
            assert state1.retry_strategy.fixed_delay == 15
            
            # Second call returns same instance (doesn't reassign)
            state2 = manager.get_or_create("_00")
            assert state1 is state2, "Should return same instance"
            
            # Strategy should still be FixedBackoffStrategy
            assert isinstance(state2.retry_strategy, FixedBackoffStrategy)

    def test_get_or_create_with_custom_strategy_preserves_existing(self) -> None:
        """GREEN: Verify calling get_or_create with custom strategy doesn't change existing state."""
        from opencode_pipelines.blueprint_implementer.steps.step_states import (
            BlueprintStepStateManager,
        )
        from opencode_pipelines.core.utils.retry_strategies import (
            FixedBackoffStrategy,
            NoRetryStrategy,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            manager = BlueprintStepStateManager(
                target_dir=Path(tmpdir), retry_strategy=FixedBackoffStrategy(fixed_delay=10)
            )
            
            # Create state with manager's strategy
            state1 = manager.get_or_create("_00")
            assert isinstance(state1.retry_strategy, FixedBackoffStrategy)
            
            # Call get_or_create again with different strategy - should NOT change existing state
            state2 = manager.get_or_create("_00", retry_strategy=NoRetryStrategy())
            
            # Should be same instance
            assert state1 is state2
            
            # Strategy should still be FixedBackoffStrategy, not NoRetryStrategy
            assert isinstance(state2.retry_strategy, FixedBackoffStrategy), (
                "Existing state's retry_strategy should not be overridden"
            )


class TestBlueprintStepStateManagerInitializeSubtask:
    """Tests for initialize_subtask() implementation.
    
    This validates the fix for ST-09 gap #2 where initialize_subtask() had a TODO
    and didn't actually create status/history files.
    """

    def test_initialize_subtask_creates_status_files(self) -> None:
        """GREEN: Verify initialize_subtask creates both .md and .json status files."""
        from opencode_pipelines.blueprint_implementer.steps.step_states import (
            BlueprintStepStateManager,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            target_dir = Path(tmpdir)
            manager = BlueprintStepStateManager(target_dir=target_dir)
            
            blueprint_path = target_dir / "blueprint.md"
            blueprint_path.write_text("# Test Blueprint")
            
            manager.initialize_subtask(prefix="_00", blueprint_path=blueprint_path)

            status_md_path = target_dir / "_00-status.md"
            status_json_path = target_dir / "_00-status.json"

            assert status_md_path.exists(), "Status markdown file should be created"
            assert status_json_path.exists(), "Status JSON file should be created"

    def test_initialize_subtask_creates_history_files(self) -> None:
        """GREEN: Verify initialize_subtask creates both .md and .json history files."""
        from opencode_pipelines.blueprint_implementer.steps.step_states import (
            BlueprintStepStateManager,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            target_dir = Path(tmpdir)
            manager = BlueprintStepStateManager(target_dir=target_dir)
            
            blueprint_path = target_dir / "blueprint.md"
            blueprint_path.write_text("# Test Blueprint")
            
            manager.initialize_subtask(prefix="_01", blueprint_path=blueprint_path)

            history_md_path = target_dir / "_01-history.md"
            history_json_path = target_dir / "_01-history.json"

            assert history_md_path.exists(), "History markdown file should be created"
            assert history_json_path.exists(), "History JSON file should be created"

    def test_initialize_subtask_sets_pending_status(self) -> None:
        """GREEN: Verify initialize_subtask sets state to PENDING status."""
        from opencode_pipelines.blueprint_implementer.steps.step_states import (
            BlueprintStepStateManager,
            SubtaskCompletionStatus,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            target_dir = Path(tmpdir)
            manager = BlueprintStepStateManager(target_dir=target_dir)
            
            blueprint_path = target_dir / "blueprint.md"
            blueprint_path.write_text("# Test Blueprint")
            
            manager.initialize_subtask(prefix="_02", blueprint_path=blueprint_path)

            state = manager.get_or_create("_02")
            assert state.status == SubtaskCompletionStatus.PENDING, (
                f"Expected PENDING status, got {state.status}"
            )

    def test_initialize_subtask_writes_correct_status_data(self) -> None:
        """GREEN: Verify initialize_subtask writes correct data to status files."""
        import json
        from opencode_pipelines.blueprint_implementer.steps.step_states import (
            BlueprintStepStateManager,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            target_dir = Path(tmpdir)
            manager = BlueprintStepStateManager(target_dir=target_dir)
            
            blueprint_path = target_dir / "blueprint.md"
            blueprint_path.write_text("# Test Blueprint")
            
            manager.initialize_subtask(prefix="_03", blueprint_path=blueprint_path)

            # Load and verify JSON file content
            status_json_path = target_dir / "_03-status.json"
            with open(status_json_path, "r") as f:
                data = json.load(f)

            assert data["prefix"] == "_03", "Prefix should match"
            assert data["status"] == "pending", "Status should be pending"
            assert data["retry_count"] == 0, "Retry count should be 0"
            assert data["last_error"] is None, "Last error should be None"
            assert str(blueprint_path) in data.get("blueprint_path", ""), (
                "Blueprint path should be recorded"
            )

    def test_initialize_subtask_creates_history_with_transition(self) -> None:
        """GREEN: Verify initialize_subtask creates history with initialization transition."""
        import json
        from opencode_pipelines.blueprint_implementer.steps.step_states import (
            BlueprintStepStateManager,
            SubtaskCompletionStatus,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            target_dir = Path(tmpdir)
            manager = BlueprintStepStateManager(target_dir=target_dir)
            
            blueprint_path = target_dir / "blueprint.md"
            blueprint_path.write_text("# Test Blueprint")
            
            manager.initialize_subtask(prefix="_04", blueprint_path=blueprint_path)

            # Load and verify history JSON file content
            history_json_path = target_dir / "_04-history.json"
            with open(history_json_path, "r") as f:
                data = json.load(f)

            assert len(data["transitions"]) == 1, "Should have one transition entry"
            
            transition = data["transitions"][0]
            assert transition["to_status"] == SubtaskCompletionStatus.PENDING.value, (
                "Transition should show PENDING status"
            )
            assert transition["event_type"] == "initialization", (
                "Event type should be initialization"
            )

    def test_initialize_subtask_multiple_prefixes(self) -> None:
        """GREEN: Verify initialize_subtask works correctly for multiple prefixes."""
        from opencode_pipelines.blueprint_implementer.steps.step_states import (
            BlueprintStepStateManager,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            target_dir = Path(tmpdir)
            manager = BlueprintStepStateManager(target_dir=target_dir)
            
            blueprint_path = target_dir / "blueprint.md"
            blueprint_path.write_text("# Test Blueprint")
            
            # Initialize multiple subtasks
            manager.initialize_subtask(prefix="_05", blueprint_path=blueprint_path)
            manager.initialize_subtask(prefix="_06", blueprint_path=blueprint_path)

            # Verify all files exist
            for prefix in ["_05", "_06"]:
                assert (target_dir / f"{prefix}-status.md").exists()
                assert (target_dir / f"{prefix}-status.json").exists()
                assert (target_dir / f"{prefix}-history.md").exists()
                assert (target_dir / f"{prefix}-history.json").exists()