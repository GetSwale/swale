# Team Orchestration

This package contains **multi-agent orchestration** primitives from Cluster 03.07.

## What Belongs Here

- `teamstep.py` - TeamStep primitive (03.07.10)
- `messaging.py` - Inter-agent messaging (send_message, broadcast, query_inbox) (03.07.30)
- `taskpool.py` - Task queue for work distribution (03.07.50)
- `lifecycle.py` - Member lifecycle management (03.07.20)
- `cluster.py` - Team cluster for hierarchical teams

## What Does NOT Belong Here

- Single-agent invocation → `agent-harness/`
- `AgentStep` primitive → `steps/agent.py`

## References

- [01.02.10: Core Package Structure](../../plans/roadmap/roadmap_agnostic_pipelines/01.02.10_core-package-structure.md)
- [Cluster 03.07.x: Agent Teams](../../plans/roadmap/roadmap_agnostic_pipelines/03.07.00_agent-teams-overview.md)
