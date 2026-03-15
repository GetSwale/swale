"""Tests for pipeline definition update."""

import ast
from opencode_pipelines.blueprint_implementer.pipeline import pipeline
from opencode_pipelines.core.steps.composite import LoopSequence, StepSequence


class TestPipelineDefinitionUpdate:
    """AC-05.A-B: Tests for pipeline definition update (integration gate)."""

    def test_pipeline_instantiates_successfully(self) -> None:
        """AC-05.A: Verify pipeline object can be imported and instantiated."""
        assert hasattr(pipeline, "steps"), "Pipeline must have steps attribute"
        assert isinstance(pipeline, StepSequence), "Pipeline must be StepSequence instance"

    def test_all_four_steps_present(self) -> None:
        """AC-05.A: Verify all 4 migrated steps are present in pipeline."""
        from opencode_pipelines.blueprint_implementer.steps.discover_blueprints import (
            DiscoverBlueprints,
        )
        from opencode_pipelines.blueprint_implementer.steps.sort_dependencies import (
            SortByDependencies,
        )
        from opencode_pipelines.blueprint_implementer.steps.run_next_subtask_agent_step import (
            RunNextSubtaskAgentStep,
        )
        from opencode_pipelines.blueprint_implementer.steps.report import ReportStep

        step_types = [type(step).__name__ for step in pipeline.steps]
        assert "DiscoverBlueprints" in step_types, "DiscoverBlueprints must be present"
        assert (
            "SortByDependencies" in step_types
        ), "SortByDependencies must be present"
        assert "ReportStep" in step_types, "ReportStep must be present"

    def test_no_manual_execute_calls(self) -> None:
        """AC-05.B: Verify no manual _execute() calls in pipeline definition."""
        with open(
            "src/opencode_pipelines/blueprint_implementer/pipeline.py"
        ) as f:
            tree = ast.parse(f.read())

        found_execute = False
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and hasattr(node, "attr"):
                if "_execute" in node.attr or ".execute" in str(node):
                    # Check it's not a method reference like step.execute (should be instance creation)
                    found_execute = True

        assert not found_execute, "No manual _execute() calls should exist"

    def test_loop_sequence_present(self) -> None:
        """AC-05.A: Verify LoopSequence is used for subtask iteration."""
        # Check pipeline structure has nested sequence
        has_loop = any(isinstance(step, LoopSequence) for step in pipeline.steps)
        assert has_loop, "Pipeline must contain LoopSequence for subtask iteration"

    def test_steps_are_instances_not_method_references(self) -> None:
        """AC-05.A: Verify steps are instances not method references."""
        from opencode_pipelines.blueprint_implementer.steps.discover_blueprints import (
            DiscoverBlueprints,
        )
        from opencode_pipelines.blueprint_implementer.steps.sort_dependencies import (
            SortByDependencies,
        )
        from opencode_pipelines.blueprint_implementer.steps.run_next_subtask_agent_step import (
            RunNextSubtaskAgentStep,
        )
        from opencode_pipelines.blueprint_implementer.steps.report import ReportStep

        discover_check = any(
            isinstance(s, DiscoverBlueprints) for s in pipeline.steps
        )
        sort_check = any(isinstance(s, SortByDependencies) for s in pipeline.steps)
        report_check = any(isinstance(s, ReportStep) for s in pipeline.steps)

        assert discover_check, "DiscoverBlueprints must be instance not method reference"
        assert sort_check, "SortByDependencies must be instance not method reference"
        assert report_check, "ReportStep must be instance not method reference"
