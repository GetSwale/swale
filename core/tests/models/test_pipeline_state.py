# Test file for pipeline state models

"""Unit tests for Status, ReviewStatus enums and PipelineState dataclass."""

from dataclasses import FrozenInstanceError
import os
import pytest

from opencode_pipelines.core.domain_types import PlanStatus, ImplementationStatus, ValidationStatus
from opencode_pipelines.core.models import ReviewStatus, PipelineState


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

        assert state.plan_status == PlanStatus.DRAFT
        assert state.implementation_status == ImplementationStatus.NOT_STARTED
        assert state.validation_status == ValidationStatus.NOT_STARTED
        assert state.loop_count == 0
        assert state.last_action == ''
        assert state.requires_human_review is False
        assert state.activity == ''

    def test_immutable(self) -> None:
        """Verify PipelineState is immutable (frozen=True)."""
        state = PipelineState()

        # Verify that read-only properties raise AttributeError when accessed via setattr
        with pytest.raises(AttributeError):
            setattr(state, 'plan_status', PlanStatus.REVIEW_COMPLETE)

        with pytest.raises(AttributeError):
            setattr(state, 'implementation_status', ImplementationStatus.COMPLETE)

    def test_custom_values(self) -> None:
        """Test creating PipelineState with custom values."""
        state = PipelineState(
            plan_status=PlanStatus.REVIEW_COMPLETE,
            implementation_status=ImplementationStatus.COMPLETE,
            validation_status=ValidationStatus.PASSING,
            loop_count=5,
            last_action='Implementation completed',
            requires_human_review=False,
            activity='All tests passed'
        )

        assert state.plan_status == PlanStatus.REVIEW_COMPLETE
        assert state.implementation_status == ImplementationStatus.COMPLETE
        assert state.validation_status == ValidationStatus.PASSING
        assert state.loop_count == 5
        assert state.last_action == 'Implementation completed'
        assert state.activity == 'All tests passed'

    def test_dataclass_repr(self) -> None:
        """Verify __repr__ output format."""
        state = PipelineState(
            plan_status=PlanStatus.REVIEW_COMPLETE,
            implementation_status=ImplementationStatus.COMPLETE,
            loop_count=3
        )

        repr_str = repr(state)
        assert 'PipelineState' in repr_str
        assert 'REVIEW_COMPLETE' in repr_str
        assert 'COMPLETE' in repr_str
