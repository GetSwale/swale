"""Artifact discovery observer implementation.

Specification: 03.08.10_artifact-discovery-observer.md

This module implements the ArtifactDiscoveryObserver — the concrete
ExecutionObserver that detects file mutations during step execution using
a two-layer strategy:

Layer 1 (Runner Manifest): Query agent backend for file operations
    reported via tool call history. Agent reference is obtained from
    the step in before_step() and stored in ObservationHandle.state.
Layer 2 (Filesystem Snapshot): Compare directory snapshots taken before
    and after step execution. Only active when watch_paths is non-empty.

Key design decisions:
- Layer 2 operation type is ground truth (filesystem state); Layer 1
  provides provenance detail (which tool call).
- All paths normalized via os.path.realpath() before merge to handle symlinks.
- Observer never raises exceptions — all errors logged, partial results returned.
- strict_mode on ArtifactPolicy causes step failure on unexpected mutations.

This is a stub. Implementation depends on:
- 02.03.11 (ArtifactPolicy, ArtifactDiscoveryResult types)
- 02.04.21 (ExecutionObserver protocol)
- 03.02.10 (FileSystemProvider)
- 03.06.10 (AgentProtocol.get_file_operations())
"""
