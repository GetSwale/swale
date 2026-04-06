# Artifact Domain

This package contains the **artifact domain model and registry** from Cluster 02.02-02.04.

## What Belongs Here

- `models.py` - Artifact, ArtifactRecord, ArtifactType, SnapshotStrategy (02.02.01)
- `registry.py` - ArtifactRegistry, AmbiguousRecordError (02.02.11)
- `contracts.py` - ArtifactRequirement, ArtifactOutput, LookupMode (02.03.01)
- `validation.py` - validate_artifact_requirements, validate_output_artifacts (02.04.11)

## What Does NOT Belong Here

- Runtime checkpointing → `core/execution/middleware.py` (CheckpointMiddleware)
- Step state tracking → `core/models/step_state.py` (StepState)
- Audit trail → `ledger/` (Cluster 04)

## References

- [01.02.10: Core Package Structure](../../plans/roadmap/roadmap_agnostic_pipelines/01.02.10_core-package-structure.md)
- [Cluster 02.02.x: Artifact Model & Registry](../../plans/roadmap/roadmap_agnostic_pipelines/02.02.00_artifact-model-overview.md)
- [Cluster 02.03.x: Artifact Contracts](../../plans/roadmap/roadmap_agnostic_pipelines/02.03.00_artifact-contracts-overview.md)
