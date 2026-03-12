"""Unit tests for WorkspacePathResolver utility."""

import os
from pathlib import Path
from unittest.mock import patch

import pytest

from opencode_pipelines.validation_engine.utils.path_resolver import (
    WorkspacePathResolver,
)


class TestWorkspacePathResolver:
    """Unit tests for WorkspacePathResolver utility following project patterns."""

    def test_get_workspace_path_constructs_correctly(self) -> None:
        """AC-00.D.1: Converts relative path to workspace absolute path."""
        result = WorkspacePathResolver.get_workspace_path("src/opencode_pipelines")
        assert result == Path("/workspace/src/opencode_pipelines")

    def test_get_ddev_path_constructs_correctly(self) -> None:
        """AC-00.D.2: Converts relative path to DDEV absolute path."""
        result = WorkspacePathResolver.get_ddev_path("src/opencode_pipelines")
        assert result == Path("/var/www/html/src/opencode_pipelines")

    def test_is_in_ddev_returns_false_when_not_set(self) -> None:
        """AC-00.D.3: Returns False when IS_DDEV_PROJECT not set."""
        with patch.dict(os.environ, {}, clear=True):
            assert WorkspacePathResolver.is_in_ddev() is False

    def test_is_in_ddev_returns_true_when_set(self) -> None:
        """AC-00.D.4: Returns True when IS_DDEV_PROJECT=true."""
        with patch.dict(os.environ, {"IS_DDEV_PROJECT": "true"}, clear=False):
            assert WorkspacePathResolver.is_in_ddev() is True

    def test_get_project_root_returns_workspace_when_not_in_ddev(self) -> None:
        """AC-00.D.5: Returns workspace root when not in DDEV."""
        with patch.dict(os.environ, {}, clear=True):
            result = WorkspacePathResolver.get_project_root()
            assert result == Path("/workspace")

    def test_get_project_root_returns_ddev_when_in_ddev(self) -> None:
        """AC-00.D.6: Returns DDEV root when in container."""
        with patch.dict(os.environ, {"IS_DDEV_PROJECT": "true"}, clear=False):
            result = WorkspacePathResolver.get_project_root()
            assert result == Path("/var/www/html")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
