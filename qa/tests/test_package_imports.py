# Smoke tests verifying the package structure is correct
import pytest
import opencode_pipelines
import opencode_pipelines.core.runner as runner
import opencode_pipelines.qa.orchestrate as orch
import opencode_pipelines.qa.orchestrate_file as orf
import opencode_pipelines.qa.steps.preflight as preflight
import opencode_pipelines.qa.steps.plan as plan
import opencode_pipelines.qa.steps.review as review
import opencode_pipelines.qa.steps.implement as implement
import opencode_pipelines.qa.steps.validate as validate
import opencode_pipelines.qa.steps.run_tests as run_tests

def test_imports():
    assert opencode_pipelines
    assert runner.CommandRunner
    assert orch.find_php_files
    assert orf.plan_field
    assert preflight.main
    assert plan.main
    assert review.main
    assert implement.main
    assert validate.main
    assert run_tests.main


if __name__ == "__main__":
    unittest.main(verbosity=2)
