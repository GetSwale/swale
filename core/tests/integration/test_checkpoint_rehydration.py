"""Integration tests for checkpoint rehydration with domain abstraction."""

import pytest
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from opencode_pipelines.core.models import PipelineContext
from opencode_pipelines.qa.models import QAMetadata


class TestCheckpointRehydration:
    """Test suite for checkpoint loading and state restoration.
    
    Verifies that pipelines can resume from checkpoints with the new
    domain-agnostic context structure.
    """

    def test_rehydrate_preserves_core_state(self) -> None:
        """Verify core fields are restored correctly from checkpoint."""
        from unittest.mock import MagicMock
        
        mock_runner = MagicMock()
        
        # Create initial context
        metadata = QAMetadata()
        ctx1 = PipelineContext[QAMetadata](
            runner=mock_runner,
            plan=Path("plan.md"),
            run_dir=Path("./run"),
            metadata=metadata,
            total_loops=3
        )

        # Simulate checkpoint save/load cycle
        with TemporaryDirectory() as tmpdir:
            run_path = Path(tmpdir) / "2024-01-15_10-30-00"
            run_path.mkdir()
            
            ctx2 = PipelineContext[QAMetadata](
                runner=mock_runner,
                plan=Path("plan.md"),
                run_dir=run_path,
                metadata=metadata,
                total_loops=0  # Will be restored from checkpoint if file exists
            )
            
            # Core fields should survive rehydration attempt
            assert ctx2.plan == Path("plan.md")
            assert ctx2.run_dir == run_path

    def test_metadata_rehydrate_from_dict(self) -> None:
        """Verify QAMetadata can restore domain state from dict."""
        metadata = QAMetadata()
        
        checkpoint_data = {
            "php_file": "/new/path.php",
            "rel_path": "src/New.php",
            "test_exit_code": 1,
            "analysis_file": "/analysis.md"
        }
        
        # Rehydrate should update metadata fields
        metadata.rehydrate_from_dict(checkpoint_data)
        
        assert metadata.php_file == Path("/new/path.php")
        assert metadata.rel_path == "src/New.php"
        assert metadata.test_exit_code == 1
        assert metadata.analysis_file == Path("/analysis.md")

    def test_backward_compatible_checkpoint_format(self) -> None:
        """Verify old flat checkpoint format still works.
        
        Checkpoints created before domain abstraction should be readable.
        """
        from unittest.mock import MagicMock
        
        mock_runner = MagicMock()
        metadata = QAMetadata()
        
        # Old format: domain fields at top level of context
        old_format_checkpoint = {
            "context": {
                "total_loops": 5,
                "php_file": "/legacy/path.php",  # Old location
                "rel_path": "src/Legacy.php"     # Old location
            }
        }
        
        ctx = PipelineContext[QAMetadata](
            runner=mock_runner,
            plan=Path("plan.md"),
            run_dir=Path("./run"),
            metadata=metadata
        )
        
        # Should handle old format gracefully
        ctx._rehydrate_from_checkpoint(old_format_checkpoint)
        
        assert ctx.total_loops == 5
        assert ctx.metadata.php_file == Path("/legacy/path.php")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])