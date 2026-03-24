from opencode_pipelines.core.models.models import PipelineMetadata
from opencode_pipelines.core.steps import LoopSequence, StepSequence
from opencode_pipelines.core.steps.base import BaseStep
from opencode_pipelines.core.steps.fn import FnStep

inner_seq: StepSequence[BaseStep[PipelineMetadata]] = StepSequence()
step = inner_seq.add_step(FnStep("implement", "Implement", lambda c: c))
print(f"Added step: {step}")
print(f"Inner seq steps: {inner_seq.steps}")
if inner_seq.steps:
    print(f"First step type: {type(inner_seq.steps[0])}")
    first_step = inner_seq.steps[0]
    if hasattr(first_step, "slug"):
        print(f"First step slug attr: {first_step.slug}")

loop = LoopSequence(
    name="Test Loop",
    slug="test-loop",
    condition=lambda c: True,
    max_loops=3,
    steps=inner_seq,
)

print(f"\nLoop steps attr type: {type(loop.steps)}")
result = inner_seq.contains_slug("implement")
print(f'Inner seq contains_slug("implement"): {result}')

# Test LoopSequence.contains_slug directly
loop_result = loop.contains_slug("implement")
print(f'Loop contains_slug("implement"): {loop_result}')
