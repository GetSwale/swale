# Agent Harness

This package provides **infrastructure for running external AI agents**. It is NOT the agents themselves, but the harness that enables the framework to invoke them.

## What Belongs Here

- `runners/` - Harness runner implementations (Native, HTTP API, Docker, etc.)
- `lifecycle.py` - `lifecycle_manager` context manager (03.06.x)
- `session.py` - Session management (fork, abort, correction messages)
- `mcp/` - MCP tool provider integration (03.06.45)

## What Does NOT Belong Here

- `AgentProtocol` interface → `core/interfaces/` (framework protocol)
- `AgentStep` primitive → `steps/agent.py` (step implementation)
- Team orchestration → `teams/`

## Why "Harness"?

This package is a **harness** (like "test harness" or "build harness") - it provides infrastructure for running external systems, not the systems themselves.

## References

- [01.02.10: Core Package Structure](../../plans/roadmap/roadmap_agnostic_pipelines/01.02.10_core-package-structure.md)
- [Cluster 03.06.x: Agent Platform Abstraction](../../plans/roadmap/roadmap_agnostic_pipelines/03.06.00_agent-platform-abstraction-overview.md)
