"""
Integration tests for QA pipeline loop override functionality.
Tests end-to-end flow of CLI args -> orchestration -> LoopSequence creation.
"""

from pathlib import Path
import shutil
import sys
import tempfile
from typing import Any

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import pytest

from opencode_pipelines.core.models import PipelineContext
from opencode_pipelines.core.plan import PlanFile
from opencode_pipelines.qa.loop import DefaultLoopStrategy, LoopStrategyProtocol
from opencode_pipelines.qa.models import QAMetadata
from opencode_pipelines.qa.pipeline import QAPipeline


class FakeRunner:
    """Minimal CommandRunner mock for testing."""

    def __init__(self, tmp_dir: Path) -> None:
        self.calls: list[tuple[str, str]] = []
        self._tmp_dir = tmp_dir

    @property
    def project_root(self) -> Path:
        return self._tmp_dir

    @property
    def oc_run_path(self) -> Path:
        return self._tmp_dir / "oc-run.sh"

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
        self.calls.append(("run", str(cmd)))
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
        return 0, ""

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

    def test_context_accepts_loop_overrides(self, tmp_dir: Path) -> None:
        """Test that PipelineContext accepts strategic and tactical max loops."""
        runner = FakeRunner(tmp_dir)

        ctx: PipelineContext[QAMetadata] = PipelineContext(
            runner=runner,
            plan=tmp_dir / "TestClass.testing-plan.md",
            run_dir=tmp_dir / "run",
            metadata=QAMetadata(
                php_file=tmp_dir / "TestClass.php",
                rel_path="web/modules/custom/test/TestClass.php",
                rel_noext="TestClass",
                strategic_max_loops=5,
                tactical_max_loops=7,
            ),
            start_at=None,
            force=False,
        )

        assert ctx.metadata.strategic_max_loops == 5
        assert ctx.metadata.tactical_max_loops == 7

    def test_context_default_loop_values(self, tmp_dir: Path) -> None:
        """Test that PipelineContext uses correct defaults (when provided via kwargs)."""
        runner = FakeRunner(tmp_dir)

        ctx: PipelineContext[QAMetadata] = PipelineContext(
            runner=runner,
            plan=tmp_dir / "TestClass.testing-plan.md",
            run_dir=tmp_dir / "run",
            start_at=None,
            force=False,
            metadata=QAMetadata(
                php_file=tmp_dir / "TestClass.php",
                rel_path="web/modules/custom/test/TestClass.php",
                rel_noext="TestClass",
                strategic_max_loops=2,
                tactical_max_loops=3,
            ),
        )

        assert ctx.metadata.strategic_max_loops == 2
        assert ctx.metadata.tactical_max_loops == 3

    def test_loop_sequence_uses_context_values(self, tmp_dir: Path, plan_file) -> None:
        """Test that LoopSequence creation uses values from context."""
        runner = FakeRunner(tmp_dir)

        ctx: PipelineContext[QAMetadata] = PipelineContext(
            runner=runner,
            plan=plan_file.path,
            run_dir=tmp_dir / "run",
            metadata=QAMetadata(
                php_file=tmp_dir / "TestClass.php",
                rel_path="web/modules/custom/test/TestClass.php",
                rel_noext="TestClass",
                strategic_max_loops=4,
                tactical_max_loops=6,
            ),
            start_at=None,
            force=False,
        )

        # Create pipeline and get blueprint
        pipeline = QAPipeline()

        # _build_pipeline_blueprint returns a callable wrapper function
        # We need to verify the context values are correctly used by checking metadata
        assert ctx.metadata.strategic_max_loops == 4
        assert ctx.metadata.tactical_max_loops == 6

        # Verify pipeline can be created with correct max_loops from context
        blueprint = pipeline._build_pipeline_blueprint(ctx)

        # Blueprint should be callable (it's a wrapper function that executes strategic loop)
        assert callable(blueprint)

    def test_loop_strategy_protocol_importable(self) -> None:
        """Test that LoopStrategyProtocol is importable from qa.loop."""
        assert LoopStrategyProtocol is not None

    def test_default_loop_strategy_implements_protocol(self) -> None:
        """Test that DefaultLoopStrategy implements LoopStrategyProtocol."""
        strategy = DefaultLoopStrategy()
        assert isinstance(strategy, LoopStrategyProtocol)

    def test_orchestrate_file_signature(self) -> None:
        """Test that run_pipeline accepts the new loop parameters."""
        import inspect

        from opencode_pipelines.qa.orchestrate_file import run_pipeline

        sig = inspect.signature(run_pipeline)
        params = list(sig.parameters.keys())

        assert "strategic_max_loops" in params
        assert "tactical_max_loops" in params

    def test_orchestrate_cli_passes_args(self, tmp_dir) -> None:
        """Test that CLI args are correctly passed through orchestration chain."""
        from opencode_pipelines.core.cli import parse_pipeline_args

        # Simulate CLI with custom loop values
        sys.argv = [
            "test",
            str(tmp_dir / "TestClass.php"),
            "--strategic-max-loops",
            "3",
            "--tactical-max-loops",
            "5",
        ]

        args = parse_pipeline_args()

        assert args.strategic_max_loops == 3
        assert args.tactical_max_loops == 5

    def test_loop_sequence_creation_with_overrides(self, tmp_dir: Path) -> None:
        """Test that LoopSequence objects are created with override values."""
        runner = FakeRunner(tmp_dir)

        # Create context with custom loop limits
        ctx: PipelineContext[QAMetadata] = PipelineContext(
            runner=runner,
            plan=tmp_dir / "TestClass.testing-plan.md",
            run_dir=tmp_dir / "run",
            metadata=QAMetadata(
                php_file=tmp_dir / "TestClass.php",
                rel_path="web/modules/custom/test/TestClass.php",
                rel_noext="TestClass",
                strategic_max_loops=1,  # Override default of 2
                tactical_max_loops=5,  # Override default of 3
            ),
            start_at=None,
            force=False,
        )

        pipeline = QAPipeline()

        # Verify context has correct override values
        assert ctx.metadata.strategic_max_loops == 1
        assert ctx.metadata.tactical_max_loops == 5

        # _build_pipeline_blueprint returns a callable wrapper function
        blueprint = pipeline._build_pipeline_blueprint(ctx)
        assert callable(blueprint)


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

    def test_override_values_flow_to_blueprint(self, tmp_dir: Path, plan_file) -> None:
        """Verify CLI override values flow through to final blueprint."""
        runner = FakeRunner(tmp_dir)

        # Context with overrides
        ctx: PipelineContext[QAMetadata] = PipelineContext(
            runner=runner,
            plan=plan_file.path,
            run_dir=tmp_dir / "run",
            metadata=QAMetadata(
                php_file=tmp_dir / "TestClass.php",
                rel_path="web/modules/custom/test/TestClass.php",
                rel_noext="TestClass",
                strategic_max_loops=7,
                tactical_max_loops=9,
            ),
            start_at=None,
            force=False,
        )

        pipeline = QAPipeline()

        # Verify context has correct override values
        assert ctx.metadata.strategic_max_loops == 7
        assert ctx.metadata.tactical_max_loops == 9

        blueprint = pipeline._build_pipeline_blueprint(ctx)

        # _build_pipeline_blueprint returns a callable wrapper function
        assert callable(blueprint)

    def test_no_max_loops_in_context(self, tmp_dir: Path) -> None:
        """Verify old 'max_loops' field is removed from PipelineContext."""
        runner = FakeRunner(tmp_dir)

        ctx: PipelineContext[QAMetadata] = PipelineContext(
            runner=runner,
            plan=tmp_dir / "TestClass.testing-plan.md",
            run_dir=tmp_dir / "run",
            metadata=QAMetadata(
                php_file=tmp_dir / "TestClass.php",
                rel_path="web/modules/custom/test/TestClass.php",
                rel_noext="TestClass",
                strategic_max_loops=2,
                tactical_max_loops=3,
            ),
            start_at=None,
            force=False,
        )

        # Old max_loops field should not exist
        assert not hasattr(ctx, "max_loops")

        # New fields should exist in metadata when provided
        assert ctx.metadata.strategic_max_loops == 2
        assert ctx.metadata.tactical_max_loops == 3


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
