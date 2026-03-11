from click.testing import CliRunner
from opencode_pipelines.blueprint_implementer.orchestrate import blueprint_implementer_pipeline

runner = CliRunner()
result = runner.invoke(blueprint_implementer_pipeline, ["--target-dir", "/nonexistent"])
print(f"Exit code: {result.exit_code}")
print(f"Exception type: {type(result.exception)}")
if result.exception:
    print(f"Exception value: {result.exception}")