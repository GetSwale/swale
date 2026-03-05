import pytest
from pathlib import Path
from unittest.mock import MagicMock, patch
from opencode_pipelines.qa.steps import analyze
from opencode_pipelines.core.models import PipelineContext
from opencode_pipelines.qa.models import QAMetadata

def test_analyze_step_run(tmp_path: Path) -> None:
    php_file = tmp_path / "Adder.php"
    php_file.write_text("<?php class Adder {}")
    analysis_file = tmp_path / "Adder.analysis.md"

    # AnalyzeStep expects the analysis_file to exist and have > 100 bytes after run
    def fake_run_oc(agent: str, prompt: str) -> None:
        analysis_file.write_text("# Analysis Findings\n" + "A" * 100)

    runner = MagicMock()
    runner.project_root = tmp_path
    runner.run_oc.side_effect = fake_run_oc

    metadata = QAMetadata(
        php_file=php_file,
        rel_path="Adder.php",
        rel_noext="Adder",
        analysis_file=analysis_file,
        strategic_max_loops=1,
        tactical_max_loops=1,
    )

    ctx = PipelineContext[QAMetadata](
        runner=runner,
        plan=tmp_path / "Adder.plan.md",
        run_dir=tmp_path / "run",
        metadata=metadata,
        start_at=None,
        force=False,
    )

    step = analyze.AnalyzeStep()
    step._execute(ctx)

    assert analysis_file.exists()
    assert analysis_file.stat().st_size >= 100
    runner.run_oc.assert_called_once()
    assert "qa-analyzer" in runner.run_oc.call_args[0]
