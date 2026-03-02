# Test for QA Pipeline functionality
import pytest
from unittest.mock import Mock, patch, MagicMock
from dataclasses import replace
from pathlib import Path
from opencode_pipelines.qa.pipeline import QAPipeline
from opencode_pipelines.core.pipeline_registry import PipelineRegistry
from opencode_pipelines.core.pipeline_configuration import PipelineConfiguration
from opencode_pipelines.core.blueprint import PipelineContext, PlanFile, Status, ReviewStatus, PipelineState, StepSequence, plan_is_complete
from opencode_pipelines.core.tests.conftest import FakeRunner


def test_qa_pipeline_creation():
    """Test that QAPipeline can be created successfully."""
    pipeline = QAPipeline()
    assert pipeline is not None
    assert isinstance(pipeline, QAPipeline)


def test_qa_pipeline_registry():
    """Test that QAPipeline has proper registry functionality."""
    pipeline = QAPipeline()
    assert isinstance(pipeline.registry, PipelineRegistry)


def test_qa_pipeline_configuration():
    """Test that QAPipeline handles configuration properly."""
    config = PipelineConfiguration("qa", ["step1", "step2"], {}, {})
    pipeline = QAPipeline(config=config)
    assert pipeline.config == config


def test_qa_pipeline_step_sequence():
    """Test that QAPipeline has proper step sequence."""
    pipeline = QAPipeline()
    sequence = pipeline.get_step_sequence()
    assert isinstance(sequence, list)
    assert len(sequence) > 0


def test_qa_pipeline_nested_loop_methods_exist():
    """Test that all nested loop methods exist in QAPipeline."""
    pipeline = QAPipeline()

    # Test that all required methods exist
    assert hasattr(pipeline, '_tactical_sequence')
    assert hasattr(pipeline, '_strategic_sequence')
    assert hasattr(pipeline, '_tactical_iteration')
    assert hasattr(pipeline, '_strategic_iteration')
    assert hasattr(pipeline, 'run_pipeline')


def test_qa_pipeline_loop_structure_methods():
    """Test that nested loop structure methods can be called."""
    pipeline = QAPipeline()

    # Create a mock context for testing
    mock_context = Mock()
    mock_context.plan = Path("/tmp/test.md")
    mock_context.max_strategic_loops = 3
    mock_context.max_tactical_retries = 2
    mock_context.start_at = None
    mock_context.strategic_loop = 0
    mock_context.tactical_loop = 0
    mock_context.total_loops = 0

    # Test that methods exist and are callable (don't need to execute fully due to step interface issues)
    assert callable(pipeline._tactical_sequence)
    assert callable(pipeline._strategic_sequence)
    assert callable(pipeline._tactical_iteration)
    assert callable(pipeline._strategic_iteration)


def test_qa_pipeline_start_at_nested(tmp_path):
    """Test that QAPipeline respects start_at even for nested steps."""
    pipeline = QAPipeline()
    runner = FakeRunner()
    plan_path = tmp_path / "test.testing-plan.md"
    plan_path.write_text("## Pipeline State\n- Plan status: `DRAFT`\n- Implementation status: `NOT_STARTED`\n- Validation status: `NOT_STARTED`\n", encoding="utf-8")

    ctx = PipelineContext(
        runner=runner,
        php_file=tmp_path / "Foo.php",
        rel_path="Foo.php",
        rel_noext="Foo",
        plan=plan_path,
        run_dir=tmp_path / "run",
        max_strategic_loops=1,
        max_tactical_retries=1,
        start_at="implement",  # Start deep inside
        force=False,
        data_root=tmp_path
    )

    # Use a mock registry with mock steps
    m_registry = PipelineRegistry()
    m_preflight = MagicMock(slug="preflight")
    m_analyze = MagicMock(slug="analyze")
    m_plan = MagicMock(slug="plan")
    m_review = MagicMock(slug="review")
    m_implement = MagicMock(slug="implement")
    m_run_tests = MagicMock(slug="run_tests")
    m_evaluate = MagicMock(slug="evaluate")
    m_validate = MagicMock(slug="validate")
    m_report = MagicMock()

    # Define behavior: run methods must return context!
    m_preflight.run.side_effect = lambda c: c
    m_analyze.run.side_effect = lambda c: c
    m_plan.run.side_effect = lambda c: c
    m_review.run.side_effect = lambda c: c
    m_implement.run.side_effect = lambda c: c
    m_run_tests.run.return_value = 0
    m_evaluate.run.side_effect = lambda c: c
    m_validate.run.side_effect = lambda c: c

    pipeline = QAPipeline(registry=m_registry)

    # Manually register steps in the registry
    for step in [m_preflight, m_analyze, m_plan, m_review, m_implement, m_run_tests, m_validate, m_evaluate]:
        m_registry.register_step(step)

    # We still need to patch the methods that create sequences to use these mocks
    # because they currently use the modules directly in lambda functions.
    def mock_tactical_sequence(ctx):
        return (StepSequence()
                .add("implement", "Implement", lambda c: m_implement.run(c))
                .add("run_tests", "Run Tests", lambda c: replace(c, test_exit_code=m_run_tests.run(c)))
                .add("evaluate", "Evaluate", lambda c: m_evaluate.run(c))
                .add("validate", "Validate", lambda c: m_validate.run(c)))

    def mock_strategic_sequence(ctx):
        return (StepSequence()
                .add("analyze", "Analyze", lambda c: m_analyze.run(c))
                .add("plan", "Plan", lambda c: m_plan.run(c))
                .add("review", "Review", lambda c: m_review.run(c))
                .add_loop("tactical", "Tactical Loop", pipeline._tactical_iteration, lambda c: not plan_is_complete(c.plan), "max_tactical_retries", child_slugs=["implement", "run_tests", "evaluate", "validate"]))

    with patch.object(pipeline, '_tactical_sequence', side_effect=mock_tactical_sequence), \
         patch.object(pipeline, '_strategic_sequence', side_effect=mock_strategic_sequence), \
         patch("opencode_pipelines.qa.pipeline.report.run", m_report.run):

        with patch("opencode_pipelines.qa.pipeline.plan_is_complete", side_effect=[False, True, True]):
            pipeline.run_pipeline(ctx)

    # Preflight should have been skipped because start_at="implement"
    assert m_preflight.run.call_count == 0
    # Strategic steps before 'implement' should have been skipped
    assert m_analyze.run.call_count == 0
    assert m_plan.run.call_count == 0
    assert m_review.run.call_count == 0
    # 'implement' and subsequent tactical steps should have run
    assert m_implement.run.call_count == 1
    assert m_run_tests.run.call_count == 1
    assert m_evaluate.run.call_count == 1
    assert m_validate.run.call_count == 1
    # Report always runs at the end
    assert m_report.run.call_count == 1


def test_qa_pipeline_tactical_loop_gating(tmp_path):
    """Test that tactical loop correctly handles start_at and subsequent iterations."""
    runner = FakeRunner()
    plan_path = tmp_path / "test.testing-plan.md"
    plan_path.write_text("## Pipeline State\n- Plan status: `DRAFT`\n- Implementation status: `NOT_STARTED`\n- Validation status: `NOT_STARTED`\n", encoding="utf-8")

    ctx = PipelineContext(
        runner=runner,
        php_file=tmp_path / "Foo.php",
        rel_path="Foo.php",
        rel_noext="Foo",
        plan=plan_path,
        run_dir=tmp_path / "run",
        max_strategic_loops=2,  # Allow 2 strategic loops
        max_tactical_retries=2, # Allow 2 tactical loops
        start_at="run_tests",
        force=False,
        data_root=tmp_path
    )

    m_registry = PipelineRegistry()
    m_preflight = MagicMock(slug="preflight")
    m_analyze = MagicMock(slug="analyze")
    m_plan = MagicMock(slug="plan")
    m_review = MagicMock(slug="review")
    m_implement = MagicMock(slug="implement")
    m_run_tests = MagicMock(slug="run_tests")
    m_evaluate = MagicMock(slug="evaluate")
    m_validate = MagicMock(slug="validate")

    m_preflight.run.side_effect = lambda c: c
    m_analyze.run.side_effect = lambda c: c
    m_plan.run.side_effect = lambda c: c
    m_review.run.side_effect = lambda c: c
    m_implement.run.side_effect = lambda c: c
    m_run_tests.run.return_value = 0
    m_evaluate.run.side_effect = lambda c: c
    m_validate.run.side_effect = lambda c: c

    pipeline = QAPipeline(registry=m_registry)
    for step in [m_preflight, m_analyze, m_plan, m_review, m_implement, m_run_tests, m_validate, m_evaluate]:
        m_registry.register_step(step)

    def mock_tactical_sequence(ctx):
        return (StepSequence()
                .add("implement", "Implement", lambda c: m_implement.run(c))
                .add("run_tests", "Run Tests", lambda c: replace(c, test_exit_code=m_run_tests.run(c)))
                .add("evaluate", "Evaluate", lambda c: m_evaluate.run(c))
                .add("validate", "Validate", lambda c: m_validate.run(c)))

    def mock_strategic_sequence(ctx):
        return (StepSequence()
                .add("analyze", "Analyze", lambda c: m_analyze.run(c))
                .add("plan", "Plan", lambda c: m_plan.run(c))
                .add("review", "Review", lambda c: m_review.run(c))
                .add_loop("tactical", "Tactical Loop", pipeline._tactical_iteration, lambda c: not plan_is_complete(c.plan), "max_tactical_retries", child_slugs=["implement", "run_tests", "evaluate", "validate"]))

    with patch.object(pipeline, '_tactical_sequence', side_effect=mock_tactical_sequence), \
         patch.object(pipeline, '_strategic_sequence', side_effect=mock_strategic_sequence):

        # Total calls to plan_is_complete:
        # 1. run_pipeline while loop: Loop 1 (False)
        # 2. _strategic_sequence Loop condition:
        #    - Iteration 1 (False)
        #    - Iteration 2 (True) -> exit tactical loop
        # 3. run_pipeline after _strategic_iteration: Loop 1 (False)
        # 4. run_pipeline while loop: Loop 2 (True) -> exit strategic loop
        with patch("opencode_pipelines.qa.pipeline.plan_is_complete", side_effect=[False, False, True, False, True]):
             pipeline.run_pipeline(ctx)

    # Loop 1: skips implement, runs run_tests, evaluate, validate
    # Loop 2: runs implement, run_tests, evaluate, validate
    assert m_implement.run.call_count == 1
    assert m_run_tests.run.call_count == 2
    assert m_evaluate.run.call_count == 2
    assert m_validate.run.call_count == 2
