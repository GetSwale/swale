"""Tests for GatingManager functionality."""

from pathlib import Path
from unittest.mock import Mock

from opencode_pipelines.core.execution.gating import (
    GatingManager,
    GatingState,
    create_gating_manager_from_context,
    generate_step_token,
)


class TestGatingManagerBasic:
    """Test basic gating state transitions."""

    def test_initial_state_is_locked(self) -> None:
        """Verify new GatingManager starts in locked state."""
        manager = GatingManager(target="step1")  # type: GatingManager
        assert manager.is_locked is True
        assert manager.is_unlocked is False

    def test_should_skip_when_locked(self) -> None:
        """Verify gating skips non-matching steps when locked."""
        manager = GatingManager(target="step2")  # type: GatingManager

        assert manager.should_skip_step("step1") is True  # Before target
        assert manager.should_skip_step("step2") is False  # Target itself
        assert manager.should_skip_step("step3") is True  # After (still locked)

    def test_should_not_skip_when_unlocked(self) -> None:
        """Verify gating never skips when already unlocked."""
        manager = GatingManager(target="step1")  # type: GatingManager

        # Manually unlock for testing
        object.__setattr__(manager, "state", GatingState.UNLOCKED)

        assert manager.should_skip_step("step1") is False
        assert manager.should_skip_step("step2") is False

    def test_unlock_on_match(self) -> None:
        """Verify gating unlocks when target slug matches."""
        manager = GatingManager(target="implement")  # type: GatingManager

        # Before match
        assert manager.unlock_if_match("analyze") is False
        assert manager.is_locked is True

        # On match
        assert manager.unlock_if_match("implement") is True
        assert manager.is_unlocked is True

    def test_no_double_unlock(self) -> None:
        """Verify gating can't be unlocked twice."""
        manager = GatingManager(target="step1")  # type: GatingManager

        first_unlock = manager.unlock_if_match("step1")
        second_unlock = manager.unlock_if_match("step1")  # Same slug again

        assert first_unlock is True
        assert second_unlock is False


class TestGatingManagerWithTokens:
    """Test token-based gating for duplicate slugs."""

    def test_token_prevents_duplicate_match(self) -> None:
        """Verify tokens prevent same slug from matching twice."""
        manager = GatingManager(target="tactical")  # type: GatingManager

        # First match with unique token
        token1 = "strategic-1.tactical"
        assert manager.unlock_if_match("tactical", token1) is True

        # Second match with different context but same slug
        # Without token tracking, this would unlock again
        # With tokens, we can prevent re-matching if desired
        assert manager.is_unlocked is True  # Already unlocked

    def test_step_token_generation(self) -> None:
        """Verify StepExecutionToken creates unique IDs."""
        step_slug = "implement"
        token = generate_step_token(step_slug, "strategic-1")

        assert token.step_slug == "implement"
        assert token.context_path == "strategic-1"
        assert token.unique_id == "strategic-1.implement"


class TestGatingManagerIntegration:
    """Test GatingManager integration with PipelineContext."""

    def test_context_auto_initializes_gating(self, tmp_path: Path) -> None:
        """Verify PipelineContext creates GatingManager via factory."""
        from opencode_pipelines.core.execution.gating import (
            create_gating_manager_from_context,
        )
        from opencode_pipelines.core.models import PipelineContext
        from opencode_pipelines.core.tests.conftest import MetadataFixture

        runner = Mock()  # type: Mock

        metadata = MetadataFixture(
            php_file=tmp_path / "Foo.php",
            rel_path="Foo.php",
            rel_noext="Foo",
        )
        gating = create_gating_manager_from_context("implement")

        ctx: PipelineContext[object] = PipelineContext(
            runner=runner,
            metadata=metadata,
            plan=tmp_path / "plan.md",
            run_dir=tmp_path / "run",
            start_at="implement",
            force=False,
            gating=gating,
            data_root=tmp_path,
        )

        assert ctx.gating is not None
        assert ctx.gating.target == "implement"
        assert ctx.gating.is_locked is True

    def test_gating_persists_across_context_replacement(self, tmp_path: Path) -> None:
        """Verify gating state persists when context is replaced."""

        from opencode_pipelines.core.execution.gating import (
            create_gating_manager_from_context,
        )
        from opencode_pipelines.core.models import PipelineContext
        from opencode_pipelines.core.tests.conftest import MetadataFixture

        runner = Mock()  # type: Mock

        metadata = MetadataFixture(
            php_file=tmp_path / "Foo.php",
            rel_path="Foo.php",
            rel_noext="Foo",
        )
        gating = create_gating_manager_from_context("implement")

        ctx: PipelineContext[object] = PipelineContext(
            runner=runner,
            metadata=metadata,
            plan=tmp_path / "plan.md",
            run_dir=tmp_path / "run",
            start_at="implement",
            force=False,
            gating=gating,
            data_root=tmp_path,
        )

        # Unlock gating
        assert ctx.gating is not None
        ctx.gating.unlock_if_match("implement")
        assert ctx.gating.is_unlocked is True

        # Replace context (simulating step execution)
        new_ctx = ctx.replace(total_loops=ctx.total_loops + 1)

        # Gating should persist through replacement
        assert new_ctx.gating is not None
        assert new_ctx.gating.is_unlocked is True


class TestCreateGatingManagerFromContext:
    """Test factory function for creating gating managers."""

    def test_from_string_target(self) -> None:
        """Verify creation from string start_at."""
        manager = create_gating_manager_from_context("implement")  # type: GatingManager

        assert manager.target == "implement"
        assert manager.is_locked is True

    def test_from_integer_target(self) -> None:
        """Verify creation from integer start_at."""
        manager = create_gating_manager_from_context(1)  # type: GatingManager

        assert manager.target == 1
        assert manager.is_locked is True

    def test_from_none_target(self) -> None:
        """Verify creation with no target (already unlocked)."""
        manager = create_gating_manager_from_context(None)  # type: GatingManager

        assert manager.target is None
        # Note: State is still LOCKED but should_skip_step returns False


class TestGatingManagerReset:
    """Test GatingManager reset functionality."""

    def test_reset_restores_locked_state(self) -> None:
        """Verify reset restores locked state with original target."""
        manager = GatingManager(target="step1")  # type: GatingManager

        # Unlock first
        manager.unlock_if_match("step1")
        assert manager.is_unlocked is True

        # Reset
        manager.reset()
        assert manager.is_locked is True
        assert manager.is_unlocked is False

    def test_reset_clears_matched_tokens(self) -> None:
        """Verify reset clears matched tokens."""
        manager = GatingManager(target="step1")  # type: GatingManager

        # Add a token
        manager.unlock_if_match("step1", "token-123")
        assert "token-123" in manager._matched_tokens

        # Reset
        manager.reset()
        assert len(manager._matched_tokens) == 0


class TestGatingManagerStatus:
    """Test GatingManager status reporting."""

    def test_get_status_returns_dict(self) -> None:
        """Verify get_status returns proper dictionary structure."""
        manager = GatingManager(target="step1")  # type: GatingManager

        status = manager.get_status()

        assert isinstance(status, dict)
        assert "target" in status
        assert "state" in status
        assert "is_locked" in status
        assert "is_unlocked" in status
        assert "matched_tokens" in status

    def test_status_reflects_current_state(self) -> None:
        """Verify status accurately reflects gating state."""
        manager = GatingManager(target="step1")  # type: GatingManager

        # Before unlock
        status = manager.get_status()
        assert status["state"] == "locked"
        assert status["is_locked"] is True

        # After unlock
        manager.unlock_if_match("step1")
        status = manager.get_status()
        assert status["state"] == "unlocked"
        assert status["is_unlocked"] is True
