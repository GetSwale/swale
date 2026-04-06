"""Artifact discovery types for detecting file mutations during step execution.

Specification: 02.03.11_artifact-discovery-types.md

This module defines the type system for artifact discovery — the process of
detecting and classifying file mutations produced by non-deterministic step
execution (primarily agent steps).

Types defined here (see spec for full definitions):
- SensitivityLevel: StrEnum (NORMAL, CONFIDENTIAL)
- FileOperationType: StrEnum (CREATED, MODIFIED, DELETED)
- FileOperationSource: StrEnum (RUNNER_REPORTED, SNAPSHOT_DETECTED, BOTH)
- FileOperation: frozen dataclass (path, operation, source)
- PathRule: frozen dataclass (pattern, snapshot_strategy, sensitivity, warn_on_mutation)
- ArtifactPolicy: frozen dataclass (watch_paths, ignore_patterns, etc.)
- ArtifactDiscoveryResult: frozen dataclass (declared_matches, discovered_artifacts, etc.)
- DEFAULT_IGNORE_PATTERNS: tuple[str, ...]

This is a stub. Implementation reserved for roadmap execution.
"""
