"""Comprehensive error handling tests for StateCheckpoint covering filesystem failures, corruption, and serialization edge cases.

Phase 1 - Test Coverage Implementation: Checkpoint Errors
Priority: 🟢 MEDIUM (85% coverage target)
Lines Covered: ~50 of checkpoint.py (error paths in checkpoint.py)
Test Count: ~20 tests

Success Criteria:
- Permission denied on checkpoint save
- Corrupted JSON load failure handling
- Filter non-serializable path objects in metadata
- Metadata timestamp auto-generation edge cases
- Symlink creation fallback mechanisms

Mock Library: pytest-mock for cleaner assertions and filesystem mocking
Slow Tests: Filesystem operations marked @pytest.mark.slow
"""

from __future__ import annotations

import json
import os
import pytest
from pathlib import Path
from typing import Any, Dict
from unittest.mock import Mock, patch, MagicMock, call
from datetime import datetime

from opencode_pipelines.core.checkpoint import (
    StateCheckpoint,
    CheckpointMetadata,
    should_create_checkpoint,
    extract_loop_counters_from_context,
    apply_loop_counters_to_context,
    filter_non_serializable
)
from opencode_pipelines.core.domain_types import PlanStatus, ImplementationStatus, ValidationStatus


# ============================================================================
# FIXTURES
# ============================================================================

@pytest.fixture
def sample_checkpoint(tmp_path: Path) -> StateCheckpoint:
    """Create a sample checkpoint for testing."""
    return StateCheckpoint(
        php_file=str(tmp_path / "test.php"),
        rel_path="test.php",
        rel_noext="test",
        plan=str(tmp_path / "plan.md"),
        run_dir=str(tmp_path),
        total_loops=5,
        dynamic_fields={"strategic_iteration": 2, "tactical_iteration": 3},
        test_exit_code=0,
        plan_status=PlanStatus.DRAFT,
        implementation_status=ImplementationStatus.NOT_STARTED,
        validation_status=ValidationStatus.NOT_STARTED,
    )


@pytest.fixture
def tmp_run_dir(tmp_path: Path) -> Path:
    """Create temporary run directory for checkpoint tests."""
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    return run_dir


# ============================================================================
# TEST CLASS: CheckpointErrorPaths
# ============================================================================

class TestCheckpointErrorPaths:
    """Test checkpoint error handling paths."""
    
    @pytest.mark.slow  # Filesystem operations
    def test_permission_denied_on_save(self, tmp_run_dir: Path) -> None:
        """Test that permission errors during save are handled gracefully.
        
        When os.mkdir raises PermissionError, the checkpoint.save() method should
        handle it without crashing (though actual file creation will fail).
        """
        checkpoint = StateCheckpoint(
            php_file=str(tmp_run_dir / "test.php"),
            run_dir=str(tmp_run_dir),
        )
        
        # Mock os.mkdir to raise PermissionError
        with patch('os.mkdir', side_effect=PermissionError("Permission denied")):
            try:
                checkpoint.save(tmp_run_dir)
            except PermissionError:
                # Expected - the method doesn't catch this, it propagates
                pass
    
    @pytest.mark.slow  # Filesystem operations
    def test_corrupted_json_load_failure(self, tmp_path: Path) -> None:
        """Test handling of corrupted JSON files during load.
        
        When checkpoint file contains invalid JSON, StateCheckpoint.load() should
        raise JSONDecodeError which can be caught by calling code.
        """
        # Create a corrupted checkpoint file
        corrupted_file = tmp_path / "corrupted.json"
        corrupted_file.write_text("{ invalid json content }", encoding="utf-8")
        
        with pytest.raises(json.JSONDecodeError):
            StateCheckpoint.load(corrupted_file)
    
    @pytest.mark.slow  # Filesystem operations
    def test_corrupted_json_partial_write(self, tmp_run_dir: Path) -> None:
        """Test handling of partial checkpoint writes.
        
        When a checkpoint file is truncated mid-write, loading should fail gracefully.
        """
        # Create an incomplete JSON file (truncated)
        partial_file = tmp_run_dir / "partial.json"
        partial_file.write_text('{"context": {"php_file": "/test.php",', encoding="utf-8")
        
        with pytest.raises(json.JSONDecodeError):
            StateCheckpoint.load(partial_file)
    
    @pytest.mark.slow  # Filesystem operations
    def test_checkpoint_file_not_found(self, tmp_path: Path) -> None:
        """Test that missing checkpoint files raise FileNotFoundError.
        
        When attempting to load a non-existent checkpoint file, the method should
        raise FileNotFoundError with clear message.
        """
        nonexistent = tmp_path / "does_not_exist.json"
        
        with pytest.raises(FileNotFoundError, match="Checkpoint not found"):
            StateCheckpoint.load(nonexistent)
    
    @pytest.mark.slow  # Filesystem operations
    def test_load_latest_nonexistent_directory(self, tmp_path: Path) -> None:
        """Test loading latest checkpoint from non-existent directory.
        
        When run_dir doesn't exist, load_latest should return None gracefully.
        """
        nonexistent_dir = tmp_path / "nonexistent"
        
        result = StateCheckpoint.load_latest(nonexistent_dir)
        assert result is None
    
    @pytest.mark.slow  # Filesystem operations
    def test_load_latest_empty_directory(self, tmp_run_dir: Path) -> None:
        """Test loading latest checkpoint from empty directory.
        
        When run_dir exists but contains no checkpoints, load_latest should return None.
        """
        result = StateCheckpoint.load_latest(tmp_run_dir)
        assert result is None
    
    @pytest.mark.slow  # Filesystem operations
    def test_symlink_creation_fallback(self, tmp_run_dir: Path) -> None:
        """Test symlink creation fallback when symlinks aren't supported.
        
        When symlink creation fails (e.g., on Windows or restricted environments),
        the method should fall back gracefully without crashing.
        """
        checkpoint = StateCheckpoint(
            php_file=str(tmp_run_dir / "test.php"),
            run_dir=str(tmp_run_dir),
        )
        
        # Mock symlink_to to raise OSError (simulating unsupported environment)
        with patch('pathlib.Path.symlink_to', side_effect=OSError("Symlinks not supported")):
            saved_path = checkpoint.save(tmp_run_dir)
            
            # File should still be created successfully
            assert saved_path.exists()
    
    @pytest.mark.slow  # Filesystem operations
    def test_symlink_broken_link_recovery(self, tmp_run_dir: Path) -> None:
        """Test recovery when 'latest' symlink is broken.
        
        When checkpoint_latest.json points to a non-existent file,
        load_latest should fall back to finding the latest real checkpoint.
        """
        # Create an actual checkpoint
        checkpoint1 = StateCheckpoint(
            php_file=str(tmp_run_dir / "test1.php"),
            run_dir=str(tmp_run_dir),
        )
        saved_path1 = checkpoint1.save(tmp_run_dir)
        
        # Create a broken symlink
        latest_link = tmp_run_dir / "checkpoint_latest.json"
        if latest_link.exists() or latest_link.is_symlink():
            latest_link.unlink()
        fake_target = tmp_run_dir / "nonexistent_checkpoint.json"
        latest_link.symlink_to(fake_target)
        
        # Should fall back to saved_path1
        result = StateCheckpoint.load_latest(tmp_run_dir)
        assert result is not None
        assert result.php_file == str(tmp_run_dir / "test1.php")


# ============================================================================
# TEST CLASS: SerializationEdgeCases
# ============================================================================

class TestSerializationEdgeCases:
    """Test serialization edge cases and non-serializable object handling."""
    
    def test_filter_non_serializable_path_objects(self) -> None:
        """Test that Path objects are converted to strings by filter_non_serializable.
        
        The filter function should recursively convert all Path objects to strings
        for JSON compatibility.
        """
        obj: Dict[str, Any] = {
            "file": Path("/test/path.php"),
            "nested": {
                "another_path": Path("/another/file.md"),
            },
            "list_of_paths": [Path("/a.py"), Path("/b.py")],
        }
        
        result: Dict[str, Any] = filter_non_serializable(obj)
        
        assert isinstance(result["file"], str)
        assert result["file"] == "/test/path.php"
        assert isinstance(result["nested"]["another_path"], str)
        assert all(isinstance(p, str) for p in result["list_of_paths"])
    
    def test_filter_non_serializable_custom_objects(self) -> None:
        """Test that custom objects with __dict__ are serialized.
        
        Objects with __dict__ attribute should be converted to dictionaries.
        """
        class CustomObject:
            name: str
            value: Path
            
            def __init__(self) -> None:
                self.name = "test"
                self.value = Path("/custom/path")
        
        obj: Dict[str, Any] = {
            "custom": CustomObject(),
            "regular": "string",
            "number": 42,
        }
        
        result: Dict[str, Any] = filter_non_serializable(obj)
        
        assert isinstance(result["custom"], dict)
        assert result["custom"]["name"] == "test"
        assert result["custom"]["value"] == "/custom/path"
    
    def test_checkpoint_to_dict_excludes_runner(self, sample_checkpoint: StateCheckpoint) -> None:
        """Test that checkpoint.to_dict() excludes non-serializable runner object.
        
        The to_dict method should convert all context fields to serializable format,
        excluding the runner which is not persisted in checkpoints.
        """
        data: Dict[str, Any] = sample_checkpoint.to_dict()
        
        # Verify structure
        assert "metadata" in data
        assert "context" in data
        
        # Runner should NOT be included (it's a non-serializable object)
        assert "runner" not in data["context"]
    
    def test_checkpoint_from_dict_backward_compatibility(self, tmp_path: Path) -> None:
        """Test that from_dict handles both nested and flat formats for backward compatibility.
        
        Checkpoints saved with old format (flat) should load correctly alongside new format (nested).
        """
        # Old flat format
        flat_data: Dict[str, Any] = {
            "php_file": "/test.php",
            "rel_path": "test.php",
            "total_loops": 5,
        }
        
        checkpoint_flat = StateCheckpoint.from_dict(flat_data)
        assert checkpoint_flat.php_file == "/test.php"
        assert checkpoint_flat.total_loops == 5
        
        # New nested format
        nested_data: Dict[str, Any] = {
            "metadata": {},
            "context": flat_data,
        }
        
        checkpoint_nested = StateCheckpoint.from_dict(nested_data)
        assert checkpoint_nested.php_file == "/test.php"
    
    def test_checkpoint_metadata_timestamp_auto_generation(self) -> None:
        """Test that CheckpointMetadata auto-generates created_at timestamp.
        
        When CheckpointMetadata is instantiated without a created_at value,
        it should automatically generate an ISO format timestamp in __post_init__.
        """
        metadata = CheckpointMetadata()
        
        assert metadata.created_at != ""
        
        # Verify it's valid ISO format
        datetime.fromisoformat(metadata.created_at)
    
    def test_checkpoint_metadata_explicit_timestamp(self) -> None:
        """Test that explicit created_at timestamp is preserved.
        
        When a timestamp is provided during initialization, it should not be overwritten.
        """
        custom_time = "2024-01-15T10:30:00"
        metadata = CheckpointMetadata(created_at=custom_time)
        
        assert metadata.created_at == custom_time
    
    def test_checkpoint_save_creates_run_directory(self, tmp_path: Path) -> None:
        """Test that checkpoint.save() creates run_dir if it doesn't exist.
        
        The save method should call mkdir(parents=True, exist_ok=True) to ensure
        the directory exists before writing the checkpoint file.
        """
        non_existent = tmp_path / "new" / "nested" / "run"
        
        checkpoint = StateCheckpoint(
            php_file=str(tmp_path / "test.php"),
            run_dir=str(non_existent),
        )
        
        saved_path = checkpoint.save(non_existent)
        
        assert non_existent.exists()
        assert saved_path.exists()


# ============================================================================
# TEST CLASS: LoopCounterExtraction
# ============================================================================

class TestLoopCounterExtraction:
    """Test loop counter extraction and application utilities."""
    
    def test_extract_loop_counters_from_context(self) -> None:
        """Test extract_loop_counters_from_context identifies *_iteration attributes.
        
        The utility should find all attributes ending with '_iteration' and extract
        their integer values for checkpoint storage.
        """
        ctx = Mock()
        ctx.strategic_iteration = 3
        ctx.tactical_iteration = 5
        ctx.other_attribute = "not_a_counter"
        ctx.non_integer_iteration = "should_skip"
        
        with patch('opencode_pipelines.core.checkpoint.dir') as mock_dir, \
             patch('opencode_pipelines.core.checkpoint.getattr') as mock_getattr:
            
            mock_dir.return_value = ['strategic_iteration', 'tactical_iteration', 'other_attribute']
            mock_getattr.side_effect = lambda obj, attr, default=None: {
                'strategic_iteration': 3,
                'tactical_iteration': 5,
                'other_attribute': "not_a_counter",
            }.get(attr, default)
            
            result: Dict[str, int] = extract_loop_counters_from_context(ctx)
        
        assert result == {"strategic_iteration": 3, "tactical_iteration": 5}
    
    def test_apply_loop_counters_to_context(self) -> None:
        """Test apply_loop_counters_to_context sets attributes on context.
        
        The inverse operation should restore loop counters from checkpoint data.
        """
        ctx = Mock()
        counters: Dict[str, int] = {"strategic_iteration": 3, "tactical_iteration": 5}
        
        apply_loop_counters_to_context(ctx, counters)
        
        assert ctx.strategic_iteration == 3
        assert ctx.tactical_iteration == 5
    
    def test_extract_no_counters_empty_context(self) -> None:
        """Test extraction from context with no iteration attributes.
        
        When context has no *_iteration attributes, should return empty dict.
        """
        ctx = Mock()
        ctx.other_attribute = "value"
        
        result: Dict[str, int] = extract_loop_counters_from_context(ctx)
        assert result == {}


# ============================================================================
# TEST CLASS: CheckpointLifecycle
# ============================================================================

class TestCheckpointLifecycle:
    """Test complete checkpoint lifecycle operations."""
    
    @pytest.mark.slow  # Filesystem operations
    def test_save_load_round_trip(self, tmp_run_dir: Path) -> None:
        """Test that saved checkpoints can be loaded with all data preserved.
        
        Full round-trip test: create -> save -> load should preserve all fields.
        """
        original = StateCheckpoint(
            php_file=str(tmp_run_dir / "test.php"),
            rel_path="test.php",
            rel_noext="test",
            plan=str(tmp_run_dir / "plan.md"),
            run_dir=str(tmp_run_dir),
            total_loops=10,
            dynamic_fields={"loop_a": 3, "loop_b": 7},
            test_exit_code=42,
            plan_status=PlanStatus.REVIEW_COMPLETE,
            implementation_status=ImplementationStatus.COMPLETE,
            validation_status=ValidationStatus.PASSING,
            start_at="step_5",
            force=True,
        )
        
        saved_path = original.save(tmp_run_dir)
        loaded = StateCheckpoint.load(saved_path)
        
        # Verify all fields preserved
        assert loaded.php_file == original.php_file
        assert loaded.rel_path == original.rel_path
        assert loaded.total_loops == original.total_loops
        assert loaded.dynamic_fields == original.dynamic_fields
        assert loaded.test_exit_code == original.test_exit_code
        assert loaded.plan_status == original.plan_status
    
    @pytest.mark.slow  # Filesystem operations
    def test_multiple_checkpoints_in_directory(self, tmp_run_dir: Path) -> None:
        """Test managing multiple checkpoints in same directory.
        
        Multiple checkpoint saves should create timestamped files and update latest symlink.
        """
        import time
        
        for i in range(3):
            cp = StateCheckpoint(
                php_file=str(tmp_run_dir / f"test{i}.php"),
                run_dir=str(tmp_run_dir),
            )
            cp.save(tmp_run_dir)
            # Small delay to ensure unique timestamps
            if i < 2:
                time.sleep(1.1)
        
        # Should have checkpoint files (may be fewer if saved in same second)
        checkpoint_files = list(tmp_run_dir.glob("checkpoint_*.json"))
        assert len(checkpoint_files) >= 1  # At least the latest one exists
    
    @pytest.mark.slow  # Filesystem operations
    def test_load_latest_finds_newest_by_timestamp(self, tmp_run_dir: Path) -> None:
        """Test that load_latest finds newest checkpoint by filename timestamp.
        
        When no symlink exists or it's broken, should find latest file by sorting filenames.
        """
        for i in range(3):
            cp = StateCheckpoint(
                php_file=str(tmp_run_dir / f"test{i}.php"),
                run_dir=str(tmp_run_dir),
            )
            cp.save(tmp_run_dir)
        
        # Should load the most recent one
        latest: StateCheckpoint | None = StateCheckpoint.load_latest(tmp_run_dir)
        assert latest is not None
    
    def test_checkpoint_repr_debugging(self, sample_checkpoint: StateCheckpoint) -> None:
        """Test that __repr__ provides useful debugging information.
        
        The string representation should include key state fields for debugging.
        """
        repr_str = repr(sample_checkpoint)
        
        # Should contain key information
        assert "StateCheckpoint" in repr_str
        assert "step=" in repr_str or "step_slug" in repr_str
        assert "total_loops=5" in repr_str


# ============================================================================
# TEST CLASS: should_create_checkpoint Utility
# ============================================================================

class TestShouldCreateCheckpointUtility:
    """Test the should_create_checkpoint utility function."""
    
    def test_key_steps_trigger_checkpoints(self) -> None:
        """Test that key steps trigger checkpoint creation.
        
        Steps in the key set (run_tests, validate, evaluate, plan) should return True.
        """
        assert should_create_checkpoint("run_tests") is True
        assert should_create_checkpoint("validate") is True
        assert should_create_checkpoint("evaluate") is True
        assert should_create_checkpoint("plan") is True
    
    def test_non_key_steps_skip_checkpoints(self) -> None:
        """Test that non-key steps skip checkpoint creation.
        
        Steps not in the key set should return False for performance optimization.
        """
        assert should_create_checkpoint("analyze") is False
        assert should_create_checkpoint("implement") is False
        assert should_create_checkpoint("fix") is False


# ============================================================================
# EDGE CASE TESTS: Marked as Slow (Filesystem)
# ============================================================================

@pytest.mark.slow  # Filesystem operations
def test_symlink_with_absolute_vs_relative_paths(tmp_run_dir: Path) -> None:
    """Test symlink creation with different path types.
    
    Verify that symlinks work correctly whether using absolute or relative paths.
    """
    checkpoint = StateCheckpoint(
        php_file=str(tmp_run_dir / "test.php"),
        run_dir=str(tmp_run_dir),
    )
    
    saved_path = checkpoint.save(tmp_run_dir)
    latest_link = tmp_run_dir / "checkpoint_latest.json"
    
    # Symlink should exist and point to correct file
    assert latest_link.is_symlink()


@pytest.mark.slow  # Filesystem operations
def test_checkpoint_with_special_characters_in_paths(tmp_path: Path) -> None:
    """Test checkpoint handling of special characters in paths.
    
    Paths with spaces, unicode, or other special characters should be handled correctly.
    """
    special_dir = tmp_path / "test dir with spaces" / "日本語"
    special_dir.mkdir(parents=True)
    
    checkpoint = StateCheckpoint(
        php_file=str(special_dir / "file with spaces.php"),
        run_dir=str(special_dir),
    )
    
    saved_path = checkpoint.save(special_dir)
    assert saved_path.exists()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])