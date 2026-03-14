import json
from pathlib import Path
from unittest.mock import MagicMock
import tempfile


def test_progress_tracker_initialization() -> None:
    """AC-00.B: ProgressTracker creates correct file path"""
    from opencode_pipelines.validation_engine.progress_tracker import ProgressTracker

    with tempfile.TemporaryDirectory() as tmpdir:
        tracker = ProgressTracker(Path(tmpdir))
        assert str(tracker.progress_file) == f"{tmpdir}/validation_progress.json"


def test_save_and_load_step() -> None:
    """AC-00.B: save_step and load_progress work correctly"""
    from opencode_pipelines.validation_engine.progress_tracker import ProgressTracker

    with tempfile.TemporaryDirectory() as tmpdir:
        tracker = ProgressTracker(Path(tmpdir))

        # Save a step
        tracker.save_step("pytest_discovery", "completed", {"modules": 5})

        # Load and verify
        progress = tracker.load_progress()
        assert "pytest_discovery" in progress
        assert progress["pytest_discovery"]["status"] == "completed"
        assert progress["pytest_discovery"]["data"]["modules"] == 5


def test_get_skippable_steps() -> None:
    """AC-00.B: get_skippable_steps returns completed steps"""
    from opencode_pipelines.validation_engine.progress_tracker import ProgressTracker

    with tempfile.TemporaryDirectory() as tmpdir:
        tracker = ProgressTracker(Path(tmpdir))

        # Save multiple steps with different statuses
        tracker.save_step("step1", "completed")
        tracker.save_step("step2", "running")
        tracker.save_step("step3", "completed")

        # Get skippable steps
        skippable = tracker.get_skippable_steps()

        assert "step1" in skippable
        assert "step3" in skippable
        assert "step2" not in skippable


def test_cleanup_removes_progress_file() -> None:
    """AC-00.B: cleanup removes progress file"""
    from opencode_pipelines.validation_engine.progress_tracker import ProgressTracker

    with tempfile.TemporaryDirectory() as tmpdir:
        tracker = ProgressTracker(Path(tmpdir))
        tracker.save_step("test", "completed")

        assert tracker.progress_file.exists()
        tracker.cleanup()
        assert not tracker.progress_file.exists()


def test_load_progress_corrupted_json() -> None:
    """AC-00.B: load_progress handles corrupted JSON gracefully"""
    from opencode_pipelines.validation_engine.progress_tracker import ProgressTracker

    with tempfile.TemporaryDirectory() as tmpdir:
        progress_file = Path(tmpdir) / "validation_progress.json"
        progress_file.write_text("not valid json {{{")

        tracker = ProgressTracker(Path(tmpdir))
        progress = tracker.load_progress()
        assert progress == {}


def test_load_progress_missing_file() -> None:
    """AC-00.B: load_progress returns empty dict when file doesn't exist"""
    from opencode_pipelines.validation_engine.progress_tracker import ProgressTracker

    with tempfile.TemporaryDirectory() as tmpdir:
        tracker = ProgressTracker(Path(tmpdir))
        progress = tracker.load_progress()
        assert progress == {}


def test_save_step_without_data() -> None:
    """AC-00.B: save_step works without optional data parameter"""
    from opencode_pipelines.validation_engine.progress_tracker import ProgressTracker

    with tempfile.TemporaryDirectory() as tmpdir:
        tracker = ProgressTracker(Path(tmpdir))
        tracker.save_step("simple_step", "pending")

        progress = tracker.load_progress()
        assert "simple_step" in progress
        assert progress["simple_step"]["status"] == "pending"
        assert progress["simple_step"]["data"] == {}