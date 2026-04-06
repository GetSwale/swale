# Step Primitives

This package contains **step primitive implementations** from Cluster 02 (Advanced Primitives).

## What Belongs Here

- `branch.py` - Branch primitive (02.05.01)
- `switch.py` - Switch primitive (02.05.11)
- `parallel.py` - Parallel primitive (02.06.10)
- `map.py` - Map primitive (02.06.11)
- `retry.py` - Retry primitive (02.07.11)
- `timeout.py` - Timeout primitive (02.07.20)
- `gate.py` - Gate primitive (02.08.10)
- `catch.py` - Catch primitive (02.08.20)
- `router.py` - Router primitive (02.09.01)
- `subpipeline.py` - SubPipeline primitive (02.11.10)
- `agent.py` - AgentStep primitive (02.12.01)

## What Does NOT Belong Here

- Core step infrastructure (`BaseStep`, `CompositeStep`, `FnStep`, etc.) → `core/steps/`
- Team orchestration (`TeamStep`) → `teams/`

## References

- [01.02.10: Core Package Structure](../../plans/roadmap/roadmap_agnostic_pipelines/01.02.10_core-package-structure.md)
- [Cluster 02: Advanced Primitives](../../plans/roadmap/roadmap_agnostic_pipelines/02.00_advanced-primitives.md)
