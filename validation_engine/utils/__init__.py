"""Utility functions for the validation engine.

This module provides shared utilities used across all validation components,
including workspace/DDEV path resolution to eliminate hard-coded paths.

Usage:
    from opencode_pipelines.validation_engine.utils.path_resolver import WorkspacePathResolver
    
    root = WorkspacePathResolver.get_project_root()  # Auto-detects host vs DDEV
    target = root / "src/opencode_pipelines"
"""

from .path_resolver import WorkspacePathResolver

__all__ = ["WorkspacePathResolver"]