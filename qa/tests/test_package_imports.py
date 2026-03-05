# Smoke tests verifying the package structure is correct
import opencode_pipelines
import opencode_pipelines.core.runner as runner
import opencode_pipelines.qa.orchestrate as orch
import opencode_pipelines.qa.orchestrate_file as orf
import opencode_pipelines.qa.steps.implement as implement
import opencode_pipelines.qa.steps.plan as plan
import opencode_pipelines.qa.steps.preflight as preflight
import opencode_pipelines.qa.steps.review as review
import opencode_pipelines.qa.steps.validate as validate


def test_imports() -> None:
    assert opencode_pipelines
    assert runner.CommandRunner is not None
    assert orch.find_php_files is not None
    assert orf.plan_is_complete is not None
    assert preflight.main is not None
    assert plan.main is not None
    assert review.main is not None
    assert implement.main is not None
    assert validate.main is not None


if __name__ == "__main__":
    import sys

    import pytest

    sys.exit(pytest.main([__file__]))
