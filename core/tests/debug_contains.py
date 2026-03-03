import sys
sys.path.insert(0, '/var/www/html/.opencode/pipelines/src')

from opencode_pipelines.core.blueprint import StepSequence, LoopSequence

inner_seq = StepSequence()
step = inner_seq.add_step('implement', 'Implement', lambda c: c)
print(f'Added step: {step}')
print(f'Inner seq steps: {inner_seq.steps}')
if inner_seq.steps:
    print(f'First step type: {type(inner_seq.steps[0])}')
    first_step = inner_seq.steps[0]
    if hasattr(first_step, 'slug'):
        print(f'First step slug attr: {first_step.slug}')

loop = LoopSequence(
    name='Test Loop',
    slug='test-loop',
    condition=lambda c: True,
    max_retries_attr='max_tactical_retries',
    steps=inner_seq
)

print(f'\nLoop steps attr type: {type(loop.steps)}')
result = loop.steps.contains_slug('implement')
print(f'Inner seq contains_slug("implement"): {result}')

# Test LoopSequence.contains_slug directly
loop_result = loop.contains_slug('implement')
print(f'Loop contains_slug("implement"): {loop_result}')