# Audit Trail & Ledger

This package contains **audit trail and ledger** functionality from Cluster 04.

## What Belongs Here

- `manager.py` - LedgerManager for global ledger storage (04.01.20)
- `query.py` - Query API for run history (04.03.20)
- `state.py` - Project state capture (04.01.10)
- `events.py` - AuditEvent and AuditEntry definitions (04.05.10)
- `retention.py` - Retention policy configuration (04.01.20)

## What Does NOT Belong Here

- Runtime checkpointing → `core/execution/middleware.py` (CheckpointMiddleware)
- Step state tracking → `core/models/step_state.py` (StepState)

## References

- [01.02.10: Core Package Structure](../../plans/roadmap/roadmap_agnostic_pipelines/01.02.10_core-package-structure.md)
- [Cluster 04: Audit Trail](../../plans/roadmap/roadmap_agnostic_pipelines/04.00_audit-trail-overview.md)
