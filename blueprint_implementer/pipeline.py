"""Blueprint Implementer pipeline definition."""

from typing import TYPE_CHECKING, TypeAlias

if TYPE_CHECKING:
    from opencode_pipelines.core.models.models import PipelineContext


from opencode_pipelines.blueprint_implementer.models import BlueprintImplementerMetadata
from opencode_pipelines.blueprint_implementer.orchestrate import has_pending_subtasks
from opencode_pipelines.blueprint_implementer.steps.discover_blueprints import (
    DiscoverBlueprints,
)
from opencode_pipelines.blueprint_implementer.steps.report import ReportStep
from opencode_pipelines.blueprint_implementer.steps.run_next_subtask_agent_step import (
    RunNextSubtaskAgentStep,
)
from opencode_pipelines.blueprint_implementer.steps.sort_dependencies import (
    SortByDependencies,
)
from opencode_pipelines.core.steps.composite import LoopSequence, StepSequence

BlueprintImplementerCtx: TypeAlias = "PipelineContext[BlueprintImplementerMetadata]"

__all__ = ["BlueprintImplementerCtx", "pipeline"]

# NEW PATTERN: Use step instances directly with add_step()
pipeline: StepSequence[BlueprintImplementerMetadata] = (
    StepSequence[BlueprintImplementerMetadata]()
    .add_step(DiscoverBlueprints())  # Pass instance, not method reference
    .add_step(SortByDependencies())
    .add_sequence(
        LoopSequence[BlueprintImplementerMetadata](
            name="Process All Pending Subtasks",
            slug="execute_subtasks",
            max_loops=3,
            condition=lambda ctx: has_pending_subtasks(ctx),
            steps=StepSequence[BlueprintImplementerMetadata]().add_step(
                RunNextSubtaskAgentStep()  # Pass instance directly
            ),
        )
    )
    .add_step(ReportStep())  # Pass instance directly
)
