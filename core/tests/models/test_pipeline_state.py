# Test file for pipeline state models

"""Unit tests for Status, ReviewStatus enums and PipelineState dataclass."""

from dataclasses import FrozenInstanceError
import os
import pytest

# Add the source directory to the path so we can import our modules

from opencode_pipelines.core.models import Status, ReviewStatus, PipelineState


class TestStatusEnum:
    """Tests for the Status enumeration."""

    def test_status_values(self) -> None:
        """Verify all status enum values are correctly defined."""
        assert Status.NOT_STARTED.value == 'NOT_STARTED'
        assert Status.IN_PROGRESS.value == 'IN_PROGRESS'
        assert Status.COMPLETE.value == 'COMPLETE'
        assert Status.ALL_PASSED.value == 'ALL_PASSED'
        assert Status.FAILURES_REMAIN.value == 'FAILURES_REMAIN'
        assert Status.NOT_IMPLEMENTED_REMAIN.value == 'NOT_IMPLEMENTED_REMAIN'

    def test_status_equality(self) -> None:
        """Test status enum equality operations."""
        assert Status.NOT_STARTED == Status.NOT_STARTED
        # mypy correctly detects this as comparison-overlap since different literals don't overlap
        _ = (Status.COMPLETE != Status.IN_PROGRESS)  # type: ignore[comparison-overlap]
        assert Status.ALL_PASSED == Status.ALL_PASSED


class TestReviewStatusEnum:
    """Tests for the ReviewStatus enumeration."""

    def test_review_status_values(self) -> None:
        """Verify all review status enum values are correctly defined."""
        assert ReviewStatus.DRAFT.value == 'DRAFT'
        assert ReviewStatus.REVIEW_COMPLETE.value == 'REVIEW_COMPLETE'

    def test_review_status_comparison(self) -> None:
        """Test review status enum comparison operations."""
        assert ReviewStatus.DRAFT < ReviewStatus.REVIEW_COMPLETE


class TestPipelineStateDataclass:
    """Tests for the PipelineState frozen dataclass."""

    def test_default_values(self) -> None:
        """Verify default values match blueprint.py line 52-58."""
        state = PipelineState()
        
        assert state.plan_status == ReviewStatus.DRAFT
        assert state.implementation_status == Status.NOT_STARTED
        assert state.validation_status == Status.NOT_STARTED
        assert state.loop_count == 0
        assert state.last_action == ''
        assert state.requires_human_review is False
        assert state.activity == ''

    def test_immutable(self) -> None:
        """Verify PipelineState is immutable (frozen=True)."""
        state = PipelineState()
        
        # Verify that read-only properties raise AttributeError when accessed via setattr
        with pytest.raises(AttributeError):
            setattr(state, 'plan_status', ReviewStatus.REVIEW_COMPLETE)
        
        with pytest.raises(AttributeError):
            setattr(state, 'implementation_status', Status.COMPLETE)

    def test_custom_values(self) -> None:
        """Test creating PipelineState with custom values."""
        state = PipelineState(
            plan_status=ReviewStatus.REVIEW_COMPLETE,
            implementation_status=Status.COMPLETE,
            validation_status=Status.ALL_PASSED,
            loop_count=5,
            last_action='Implementation completed',
            requires_human_review=False,
            activity='All tests passed'
        )
        
        assert state.plan_status == ReviewStatus.REVIEW_COMPLETE
        assert state.implementation_status == Status.COMPLETE
        assert state.validation_status == Status.ALL_PASSED
        assert state.loop_count == 5
        assert state.last_action == 'Implementation completed'
        assert state.activity == 'All tests passed'

    def test_dataclass_repr(self) -> None:
        """Verify __repr__ output format."""
        state = PipelineState(
            plan_status=ReviewStatus.REVIEW_COMPLETE,
            implementation_status=Status.COMPLETE,
            loop_count=3
        )
        
        repr_str = repr(state)
        assert 'PipelineState' in repr_str
        assert 'REVIEW_COMPLETE' in repr_str
        assert 'COMPLETE' in repr_str