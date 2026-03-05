import pytest
from pathlib import Path
from typing import Dict, Any
from unittest.mock import MagicMock
from opencode_pipelines.core.interfaces import CommandRunnerProtocol
from opencode_pipelines.core.models import PipelineContext
from opencode_pipelines.qa.models import QAMetadata


class TestRehydrationLogic:
    """Test suite for domain-agnostic rehydration logic."""

    def test_rehydrate_delegates_to_metadata(self) -> None:
        """Verify that core delegates path reconstruction to metadata.
        
        Core should not directly set php_file, rel_path etc. - these are 
        domain-specific and must be handled by QAMetadata.rehydrate_from_dict().
        """
        runner = MagicMock(spec=CommandRunnerProtocol)
        metadata = QAMetadata()
        
        ctx: PipelineContext[QAMetadata] = PipelineContext(
            runner=runner,
            plan=Path("plan.md"),
            run_dir=Path("./run"),
            metadata=metadata
        )
        
        checkpoint_data: Dict[str, Any] = {
            "context": {
                "total_loops": 5,
                "php_file": "/new/path.php",
                "rel_path": "src/New.php",
                "analysis_file": "/analysis.md"
            }
        }
        
        # Rehydrate should update metadata, not context directly
        ctx._rehydrate_from_checkpoint(checkpoint_data)
        
        # Core fields updated correctly
        assert ctx.total_loops == 5
        
        # Domain fields moved to metadata
        assert ctx.metadata.php_file == Path("/new/path.php")
        assert ctx.metadata.rel_path == "src/New.php"
        assert ctx.metadata.analysis_file == Path("/analysis.md")

    def test_rehydrate_graceful_failure(self) -> None:
        """Verify that rehydration failures don't crash the pipeline.
        
        If metadata.rehydrate_from_dict() raises an exception, core should
        log and continue rather than failing completely.
        """
        runner = MagicMock(spec=CommandRunnerProtocol)
        
        # Create metadata that will fail on rehydration
        class FailingMetadata(QAMetadata):
            def rehydrate_from_dict(self, data: Dict[str, Any]) -> None:
                raise RuntimeError("Intentional failure")
        
        metadata = FailingMetadata()
        
        ctx: PipelineContext[QAMetadata] = PipelineContext(
            runner=runner,
            plan=Path("plan.md"),
            run_dir=Path("./run"),
            metadata=metadata
        )
        
        checkpoint_data: Dict[str, Any] = {
            "context": {
                "total_loops": 10,
                "php_file": "/path.php"
            }
        }
        
        # Should not raise exception, just log warning
        ctx._rehydrate_from_checkpoint(checkpoint_data)
        
        # Core fields still updated (partial success)
        assert ctx.total_loops == 10

    def test_update_statuses_raises_not_implemented(self) -> None:
        """Verify that core's update_statuses() raises NotImplementedError.
        
        Status tracking is domain-specific and should never be called from core.
        """
        runner = MagicMock(spec=CommandRunnerProtocol)
        metadata = QAMetadata()
        
        ctx: PipelineContext[QAMetadata] = PipelineContext(
            runner=runner,
            plan=Path("plan.md"),
            run_dir=Path("./run"),
            metadata=metadata
        )
        
        # Should raise NotImplementedError to prevent misuse
        with pytest.raises(NotImplementedError):
            ctx.update_statuses()

    def test_backward_compatibility_with_nested_metadata(self) -> None:
        """Verify rehydration works with both flat and nested checkpoint formats.
        
        Old checkpoints store domain fields at top level:
          {"php_file": "...", "rel_path": "..."}
        
        New checkpoints nest them under metadata:
          {"metadata": {"php_file": "...", "rel_path": "..."}}
        
        Both should work correctly.
        """
        runner = MagicMock(spec=CommandRunnerProtocol)
        
        # Test flat format (old)
        metadata1 = QAMetadata()
        ctx1 = PipelineContext(
            runner=runner,
            plan=Path("plan.md"),
            run_dir=Path("./run"),
            metadata=metadata1
        )
        
        flat_checkpoint: Dict[str, Any] = {
            "context": {
                "php_file": "/flat/path.php",
                "rel_path": "src/Flat.php"
            }
        }
        ctx1._rehydrate_from_checkpoint(flat_checkpoint)
        assert ctx1.metadata.php_file == Path("/flat/path.php")
        
        # Test nested format (new)
        metadata2 = QAMetadata()
        ctx2 = PipelineContext(
            runner=runner,
            plan=Path("plan.md"),
            run_dir=Path("./run"),
            metadata=metadata2
        )
        
        nested_checkpoint: Dict[str, Any] = {
            "context": {
                "metadata": {
                    "php_file": "/nested/path.php",
                    "rel_path": "src/Nested.php"
                }
            }
        }
        ctx2._rehydrate_from_checkpoint(nested_checkpoint)
        assert ctx2.metadata.php_file == Path("/nested/path.php")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])