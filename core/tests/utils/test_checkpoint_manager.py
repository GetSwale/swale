"""Test cases for checkpoint_manager module."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING

from pytest import fixture

if TYPE_CHECKING:
    from pytest import MonkeyPatch

    from opencode_pipelines.core.utils.checkpoint_manager import CheckpointManager


@fixture
def mock_checkpoint_dir(tmp_path: Path, monkeypatch: MonkeyPatch) -> Path:
    """Mock the checkpoint directory to use a temporary path."""
    checkpoint_dir = tmp_path / "runs" / "test_run" / "checkpoints"
    checkpoint_dir.mkdir(parents=True, exist_ok=True)

    # We need to monkeypatch the CheckpointManager.__post_init__
    # to use this temporary directory.
    from opencode_pipelines.core.utils.checkpoint_manager import CheckpointManager

    _original_init = CheckpointManager.__post_init__

    def mocked_post_init(self: CheckpointManager) -> None:
        object.__setattr__(self, "checkpoint_dir", checkpoint_dir)
        checkpoint_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(CheckpointManager, "__post_init__", mocked_post_init)
    return checkpoint_dir


class TestCheckpointManager:
    """Test cases for CheckpointManager class (AC-03.1)."""

    def test_checkpoint_manager_creation(self, mock_checkpoint_dir: Path) -> None:
        """Verify CheckpointManager can be instantiated."""
        from opencode_pipelines.core.utils.checkpoint_manager import CheckpointManager

        manager = CheckpointManager(run_id="test_run")
        assert manager.run_id == "test_run"
        assert isinstance(manager.checkpoint_dir, Path)

    def test_checkpoint_manager_creates_directory(
        self, mock_checkpoint_dir: Path
    ) -> None:
        """Verify checkpoint directory is created on initialization."""
        from opencode_pipelines.core.utils.checkpoint_manager import CheckpointManager

        manager = CheckpointManager(run_id="test_run")
        assert manager.checkpoint_dir.exists()

    def test_save_file_checkpoint_creates_json(self, mock_checkpoint_dir: Path) -> None:
        """Verify save_file_checkpoint creates JSON file (AC-03.1)."""
        from opencode_pipelines.core.utils.checkpoint_manager import CheckpointManager

        manager = CheckpointManager(run_id="test_run")

        test_file = Path("src/test.py")
        manager.save_file_checkpoint(
            file_path=test_file, error_class="missing_return_type", status="success"
        )

        checkpoint_file = manager.checkpoint_dir / "test_missing_return_type.json"
        assert checkpoint_file.exists()

    def test_save_file_checkpoint_json_structure(
        self, mock_checkpoint_dir: Path
    ) -> None:
        """Verify save_file_checkpoint creates correct JSON structure (AC-03.1)."""
        from opencode_pipelines.core.utils.checkpoint_manager import CheckpointManager

        manager = CheckpointManager(run_id="test_run")

        test_file = Path("src/test.py")
        manager.save_file_checkpoint(
            file_path=test_file,
            error_class="missing_return_type",
            status="success",
            details={"error_count": 5},
        )

        checkpoint_file = manager.checkpoint_dir / "test_missing_return_type.json"
        content = json.loads(checkpoint_file.read_text())

        assert content["status"] == "success"
        assert content["run_id"] == "test_run"
        assert isinstance(content.get("timestamp"), str)
        assert content.get("error_count") == 5

    def test_restore_file_checkpoint_returns_dict(
        self, mock_checkpoint_dir: Path
    ) -> None:
        """Verify restore_file_checkpoint returns checkpoint dict (AC-03.1)."""
        from opencode_pipelines.core.utils.checkpoint_manager import CheckpointManager

        manager = CheckpointManager(run_id="test_run")

        test_file = Path("src/test.py")
        manager.save_file_checkpoint(
            file_path=test_file, error_class="missing_return_type", status="success"
        )

        restored = manager.restore_file_checkpoint(
            file_path=test_file, error_class="missing_return_type"
        )

        assert isinstance(restored, dict)
        assert restored["status"] == "success"

    def test_restore_nonexistent_checkpoint_returns_none(
        self, mock_checkpoint_dir: Path
    ) -> None:
        """Verify restore returns None for missing checkpoint (AC-03.1)."""
        from opencode_pipelines.core.utils.checkpoint_manager import CheckpointManager

        manager = CheckpointManager(run_id="test_run")

        result = manager.restore_file_checkpoint(
            file_path=Path("nonexistent.py"), error_class="missing_return_type"
        )

        assert result is None

    def test_save_phase_checkpoint(self, mock_checkpoint_dir: Path) -> None:
        """Verify save_phase_checkpoint creates phase checkpoint (AC-03.1)."""
        from opencode_pipelines.core.utils.checkpoint_manager import CheckpointManager

        manager = CheckpointManager(run_id="test_run")
        manager.save_phase_checkpoint(phase="type_annotation", run_id="test_run")

        checkpoint_file = manager.checkpoint_dir / "phase_type_annotation.json"
        assert checkpoint_file.exists()

        content = json.loads(checkpoint_file.read_text())
        assert content["phase"] == "type_annotation"
        assert content["run_id"] == "test_run"


class TestSaveCheckpoint:
    """Test cases for save_checkpoint function (AC-03.2)."""

    def test_save_checkpoint_function_exists(self) -> None:
        """Verify save_checkpoint function exists (AC-03.2)."""
        from opencode_pipelines.core.utils.checkpoint_manager import save_checkpoint

        assert callable(save_checkpoint)

    def test_save_checkpoint_creates_file(self, mock_checkpoint_dir: Path) -> None:
        """Verify save_checkpoint creates checkpoint file."""
        from opencode_pipelines.core.utils.checkpoint_manager import save_checkpoint

        save_checkpoint(
            run_id="test_run",
            file_path=Path("src/test.py"),
            error_class="missing_return_type",
            status="success",
        )

        checkpoint_file = mock_checkpoint_dir / "test_missing_return_type.json"
        assert checkpoint_file.exists()

    def test_save_checkpoint_includes_details(self, mock_checkpoint_dir: Path) -> None:
        """Verify save_checkpoint merges details correctly."""
        from opencode_pipelines.core.utils.checkpoint_manager import save_checkpoint

        save_checkpoint(
            run_id="test_run",
            file_path=Path("src/test.py"),
            error_class="missing_return_type",
            status="success",
            details={"error_count": 5},
        )

        checkpoint_file = mock_checkpoint_dir / "test_missing_return_type.json"
        content = json.loads(checkpoint_file.read_text())

        assert content["status"] == "success"
        assert content.get("error_count") == 5


class TestShouldRollback:
    """Test cases for should_rollback function (AC-03.3)."""

    def test_should_rollback_function_exists(self) -> None:
        """Verify should_rollback function exists (AC-03.3)."""
        from opencode_pipelines.core.utils.checkpoint_manager import should_rollback

        assert callable(should_rollback)

    def test_should_rollback_returns_false_on_success(
        self, mock_checkpoint_dir: Path
    ) -> None:
        """Verify should_rollback returns False when status is success (AC-03.3)."""
        from opencode_pipelines.core.utils.checkpoint_manager import (
            save_checkpoint,
            should_rollback,
        )

        save_checkpoint(
            run_id="test_run",
            file_path=Path("src/test.py"),
            error_class="missing_return_type",
            status="success",
        )

        result = should_rollback(
            Path("src/test.py"), "missing_return_type", run_id="test_run"
        )
        assert result is False

    def test_should_rollback_returns_true_on_rollback_needed(
        self, mock_checkpoint_dir: Path
    ) -> None:
        """Verify should_rollback returns True when rollback needed (AC-03.3)."""
        from opencode_pipelines.core.utils.checkpoint_manager import (
            save_checkpoint,
            should_rollback,
        )

        save_checkpoint(
            run_id="test_run",
            file_path=Path("src/test.py"),
            error_class="missing_return_type",
            status="rollback_needed",
        )

        result = should_rollback(
            Path("src/test.py"), "missing_return_type", run_id="test_run"
        )
        assert result is True

    def test_should_rollback_returns_true_on_no_checkpoint(
        self, mock_checkpoint_dir: Path
    ) -> None:
        """Verify should_rollback returns True when no checkpoint exists."""
        from opencode_pipelines.core.utils.checkpoint_manager import should_rollback

        result = should_rollback(
            Path("nonexistent.py"), "missing_return_type", run_id="test_run"
        )
        assert result is True
