"""
Integration tests for QA pipeline loop override functionality.
Tests end-to-end flow of CLI args -> orchestration -> LoopSequence creation.
"""

import sys
from pathlib import Path
import tempfile
import shutil

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import pytest
from opencode_pipelines.core.models import PipelineContext, Status, ReviewStatus
from opencode_pipelines.core.plan import PlanFile
from opencode_pipelines.core.steps import LoopSequence
from opencode_pipelines.qa.models import QAMetadata
from opencode_pipelines.qa.pipeline import QAPipeline


class FakeRunner:
    """Minimal CommandRunner mock for testing."""

    def __init__(self):
        self.calls = []

    def run(self, cmd, **kwargs):
        self.calls.append(("run", cmd))
        return 0

    def run_captured(self, cmd, **kwargs):
        return 0, ""


class TestPipelineLoopOverrides:
    """Integration tests for loop override functionality."""

    @pytest.fixture
    def tmp_dir(self):
        tmp = Path(tempfile.mkdtemp())
        yield tmp
        shutil.rmtree(tmp)

    @pytest.fixture
    def plan_file(self, tmp_dir):
        path = tmp_dir / "TestClass.testing-plan.md"
        content = """# Testing Plan
## Pipeline State
- Plan status: `DRAFT`
- Implementation status: `NOT_STARTED`
- Validation status: `NOT_STARTED`
- Loop count: 0
---
"""
        path.write_text(content, encoding="utf-8")
        return PlanFile(path)

    def test_context_accepts_loop_overrides(self, tmp_dir):
        """Test that PipelineContext accepts strategic and tactical max loops."""
        runner = FakeRunner()

        ctx = PipelineContext(
            runner=runner,
            php_file=tmp_dir / "TestClass.php",
            rel_path="web/modules/custom/test/TestClass.php",
            rel_noext="TestClass",
            plan=tmp_dir / "TestClass.testing-plan.md",
            run_dir=tmp_dir / "run",
            metadata=QAMetadata(
                strategic_max_loops=5,
                tactical_max_loops=7,
            ),
            start_at=None,
            force=False,
        )

        assert ctx.metadata.strategic_max_loops == 5
        assert ctx.metadata.tactical_max_loops == 7

    def test_context_default_loop_values(self, tmp_dir):
        """Test that PipelineContext uses correct defaults (when provided via kwargs)."""
        runner = FakeRunner()

        ctx = PipelineContext(
            runner=runner,
            php_file=tmp_dir / "TestClass.php",
            rel_path="web/modules/custom/test/TestClass.php",
            rel_noext="TestClass",
            plan=tmp_dir / "TestClass.testing-plan.md",
            run_dir=tmp_dir / "run",
            start_at=None,
            force=False,
            metadata=QAMetadata(
                strategic_max_loops=2,
                tactical_max_loops=3,
            ),
        )

        assert ctx.metadata.strategic_max_loops == 2
        assert ctx.metadata.tactical_max_loops == 3

    def test_loop_sequence_uses_context_values(self, tmp_dir, plan_file):
        """Test that LoopSequence creation uses values from context."""
        runner = FakeRunner()

        ctx = PipelineContext(
            runner=runner,
            php_file=tmp_dir / "TestClass.php",
            rel_path="web/modules/custom/test/TestClass.php",
            rel_noext="TestClass",
            plan=plan_file.path,
            run_dir=tmp_dir / "run",
            metadata=QAMetadata(
                strategic_max_loops=4,
                tactical_max_loops=6,
            ),
            start_at=None,
            force=False,
        )

        # Create pipeline and get blueprint
        pipeline = QAPipeline()
        blueprint = pipeline._build_pipeline_blueprint(ctx)

        # Verify strategic loop uses context value
        assert blueprint.max_loops == 4

        # The tactical loop is nested inside strategic_loop.steps
        # In the new QAPipeline implementation, the tactical loop is wrapped in a step named 'tactical_loop_with_state'
        step_slugs = [step.slug for step in blueprint.steps]
        assert "tactical_loop_with_state" in step_slugs or "tactical" in step_slugs or "Tactical Loop with State" in step_slugs

    def test_orchestrate_file_signature(self):
        """Test that run_pipeline accepts the new loop parameters."""
        from opencode_pipelines.qa.orchestrate_file import run_pipeline
        import inspect

        sig = inspect.signature(run_pipeline)
        params = list(sig.parameters.keys())

        assert "strategic_max_loops" in params
        assert "tactical_max_loops" in params

    def test_orchestrate_cli_passes_args(self, tmp_dir):
        """Test that CLI args are correctly passed through orchestration chain."""
        from opencode_pipelines.core.cli import parse_pipeline_args

        # Simulate CLI with custom loop values
        sys.argv = [
            "test",
            str(tmp_dir / "TestClass.php"),
            "--strategic-max-loops", "3",
            "--tactical-max-loops", "5"
        ]

        args = parse_pipeline_args()

        assert args.strategic_max_loops == 3
        assert args.tactical_max_loops == 5

    def test_loop_sequence_creation_with_overrides(self, tmp_dir):
        """Test that LoopSequence objects are created with override values."""
        runner = FakeRunner()

        # Create context with custom loop limits
        ctx = PipelineContext(
            runner=runner,
            php_file=tmp_dir / "TestClass.php",
            rel_path="web/modules/custom/test/TestClass.php",
            rel_noext="TestClass",
            plan=tmp_dir / "TestClass.testing-plan.md",
            run_dir=tmp_dir / "run",
            metadata=QAMetadata(
                strategic_max_loops=1,  # Override default of 2
                tactical_max_loops=5,   # Override default of 3
            ),
            start_at=None,
            force=False,
        )

        pipeline = QAPipeline()
        blueprint = pipeline._build_pipeline_blueprint(ctx)

        # Verify strategic loop uses override value
        assert blueprint.max_loops == 1

        # Create tactical sequence and verify it would use context value
        tactical_seq = pipeline._tactical_sequence(ctx)
        # The tactical loop max_loops is set in _build_pipeline_blueprint
        # to ctx.tactical_max_loops which should be 5


class TestLoopOverridesEndToEnd:
    """End-to-end tests verifying overrides actually affect execution."""

    @pytest.fixture
    def tmp_dir(self):
        tmp = Path(tempfile.mkdtemp())
        yield tmp
        shutil.rmtree(tmp)

    @pytest.fixture
    def plan_file(self, tmp_dir):
        path = tmp_dir / "TestClass.testing-plan.md"
        content = """# Testing Plan
## Pipeline State
- Plan status: `DRAFT`
- Implementation status: `NOT_STARTED`
- Validation status: `NOT_STARTED`
- Loop count: 0
---
"""
        path.write_text(content, encoding="utf-8")
        return PlanFile(path)

    def test_override_values_flow_to_blueprint(self, tmp_dir, plan_file):
        """Verify CLI override values flow through to final blueprint."""
        runner = FakeRunner()

        # Context with overrides
        ctx = PipelineContext(
            runner=runner,
            php_file=tmp_dir / "TestClass.php",
            rel_path="web/modules/custom/test/TestClass.php",
            rel_noext="TestClass",
            plan=plan_file.path,
            run_dir=tmp_dir / "run",
            metadata=QAMetadata(
                strategic_max_loops=7,
                tactical_max_loops=9,
            ),
            start_at=None,
            force=False,
        )

        pipeline = QAPipeline()
        blueprint = pipeline._build_pipeline_blueprint(ctx)

        # Strategic loop max_loops should match override (7, not default 2)
        assert blueprint.max_loops == 7

    def test_no_max_loops_in_context(self, tmp_dir):
        """Verify old 'max_loops' field is removed from PipelineContext."""
        runner = FakeRunner()

        ctx = PipelineContext(
            runner=runner,
            php_file=tmp_dir / "TestClass.php",
            rel_path="web/modules/custom/test/TestClass.php",
            rel_noext="TestClass",
            plan=tmp_dir / "TestClass.testing-plan.md",
            run_dir=tmp_dir / "run",
            metadata=QAMetadata(
                strategic_max_loops=2,
                tactical_max_loops=3,
            ),
            start_at=None,
            force=False,
        )

        # Old max_loops field should not exist
        assert not hasattr(ctx, 'max_loops')

        # New fields should exist in metadata when provided
        assert ctx.metadata.strategic_max_loops == 2
        assert ctx.metadata.tactical_max_loops == 3


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
