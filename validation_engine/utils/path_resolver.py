"""Workspace and DDEV path resolution utilities."""

import os
from pathlib import Path


class WorkspacePathResolver:
    """Centralized workspace/DDEV path mapping utility.

    This class provides consistent path resolution between host workspace
    (/workspace) and DDEV container (/var/www/html), eliminating the 8+
    hard-coded path copies mentioned in the problem statement.

    Usage:
        root = WorkspacePathResolver.get_project_root()
        target = root / "src/opencode_pipelines"
    """

    HOST_WORKSPACE = "/workspace"
    DDEV_CONTAINER_PATH = "/var/www/html"

    @classmethod
    def get_workspace_path(cls, relative_path: str) -> Path:
        """Convert relative path to host workspace absolute path.

        Args:
            relative_path: Relative path from project root

        Returns:
            Absolute Path object pointing to /workspace/relative_path
        """
        return Path(cls.HOST_WORKSPACE) / relative_path

    @classmethod
    def get_ddev_path(cls, relative_path: str) -> Path:
        """Convert relative path to DDEV container absolute path.

        Args:
            relative_path: Relative path from project root

        Returns:
            Absolute Path object pointing to /var/www/html/relative_path
        """
        return Path(cls.DDEV_CONTAINER_PATH) / relative_path

    @classmethod
    def is_in_ddev(cls) -> bool:
        """Check if running inside DDEV container.

        Returns:
            True if IS_DDEV_PROJECT env var equals 'true'
        """
        return os.environ.get("IS_DDEV_PROJECT") == "true"

    @classmethod
    def get_project_root(cls) -> Path:
        """Get project root path, auto-detecting host vs container.

        Returns:
            Absolute Path to project root (workspace or DDEV based on context)
        """
        if cls.is_in_ddev():
            return Path(cls.DDEV_CONTAINER_PATH)
        return Path(cls.HOST_WORKSPACE)
