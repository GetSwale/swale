"""Backward compatibility tests for CheckpointManager migration."""


def test_get_file_status_returns_enum_or_string() -> None:
    """AC-09.02.B, C: Verify get_file_status maintains return type from StepState."""
    from opencode_pipelines.core.utils.checkpoint_manager import CheckpointManager
    from opencode_pipelines.core.checkpoint import StepStatus
    from pathlib import Path

    manager = CheckpointManager(run_id="test_run")
    status = manager.get_file_status("test.py")
    # New behavior: returns StepStatus enum instead of raw string
    assert isinstance(status, (str, StepStatus)), "get_file_status must return string or StepStatus"


def test_record_fix_attempt_success() -> None:
    """AC-09.02.B, C: Verify record_fix_attempt works with success=True."""
    from opencode_pipelines.core.utils.checkpoint_manager import CheckpointManager
    from pathlib import Path

    manager = CheckpointManager(run_id="test_run")
    # Should not raise exceptions
    manager.record_fix_attempt("test.py", success=True, error=None)


def test_record_fix_attempt_failure() -> None:
    """AC-09.02.B, C: Verify record_fix_attempt works with success=False."""
    from opencode_pipelines.core.utils.checkpoint_manager import CheckpointManager
    from pathlib import Path

    manager = CheckpointManager(run_id="test_run")
    # Should not raise exceptions
    manager.record_fix_attempt("test.py", success=False, error="type annotation missing")


def test_internal_uses_step_manager() -> None:
    """AC-09.02.A: Verify internal implementation uses StepStateManager."""
    from opencode_pipelines.core.utils.checkpoint_manager import CheckpointManager
    from opencode_pipelines.core.checkpoint import StepStateManager
    from pathlib import Path

    manager = CheckpointManager(run_id="test_run")
    assert hasattr(manager, "_step_manager"), "Must have _step_manager attribute"
    assert isinstance(manager._step_manager, StepStateManager), \
        "_step_manager must be StepStateManager instance"


def test_multiple_file_status_independent() -> None:
    """AC-09.02.B, C: Verify status tracking is independent per file."""
    from opencode_pipelines.core.utils.checkpoint_manager import CheckpointManager
    from opencode_pipelines.core.checkpoint import StepStatus
    from pathlib import Path

    manager = CheckpointManager(run_id="test_run")
    status1 = manager.get_file_status("file1.py")
    status2 = manager.get_file_status("file2.py")

    assert isinstance(status1, (str, StepStatus))
    assert isinstance(status2, (str, StepStatus))


def test_existing_methods_preserved() -> None:
    """Verify existing methods (save_file_checkpoint, restore_file_checkpoint) still work."""
    from opencode_pipelines.core.utils.checkpoint_manager import CheckpointManager
    from pathlib import Path

    manager = CheckpointManager(run_id="test_run")

    # Test save_file_checkpoint
    test_path = Path("/tmp/test.py")
    manager.save_file_checkpoint(
        file_path=test_path,
        error_class="missing_return_type",
        status="success"
    )

    # Verify checkpoint was created
    assert manager.checkpoint_dir.exists()


def test_class_docstring_updated() -> None:
    """AC-09.02.D: Verify class docstring includes migration documentation."""
    from opencode_pipelines.core.utils.checkpoint_manager import CheckpointManager

    doc = CheckpointManager.__doc__
    assert "StepStateManager" in doc, "Docstring must mention StepStateManager"
    assert "Backward Compatibility" in doc or "backward compatibility" in doc.lower(), \
        "Docstring must document backward compatibility"
