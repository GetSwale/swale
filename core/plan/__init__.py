# Plan package exports

"""Public API for plan management in the opencode_pipelines.core package."""

from opencode_pipelines.core.plan.file import PlanFile
from opencode_pipelines.core.plan.orchestration import BasePipeline
from opencode_pipelines.core.plan.validation import (
    plan_is_complete,
    snapshot_plan,
    validate_plan_detailed,
)

# NOTE: PipelineConfiguration NOT exported - internal dependency only
__all__ = [
    "BasePipeline",
    "PlanFile",
    "plan_is_complete",
    "snapshot_plan",
    "validate_plan_detailed",
]
