"""Tests for domain abstraction and context isolation."""

import pytest
from pathlib import Path
from opencode_pipelines.core.models import PipelineContext
from opencode_pipelines.qa.models import QAMetadata


class TestDomainAbstraction:
    """Test suite verifying complete separation of core and domain logic.
    
    These tests ensure that the core PipelineContext remains completely
    domain-agnostic and cannot be used to store or access domain-specific
    fields like php_file, rel_path, etc.
    """

    def test_core_context_has_no_domain_fields(self):
        """Verify PipelineContext does not accept domain-specific parameters."""
        from unittest.mock import MagicMock
        
        mock_runner = MagicMock()
        metadata = QAMetadata()
        
        # Should work with core-only parameters
        ctx = PipelineContext[QAMetadata](
            runner=mock_runner,
            plan=Path("plan.md"),
            run_dir=Path("./run"),
            metadata=metadata
        )
        
        # Verify domain fields are NOT direct attributes
        assert not hasattr(ctx, 'php_file'), "Core should not have php_file attribute"
        assert not hasattr(ctx, 'rel_path'), "Core should not have rel_path attribute"
        assert not hasattr(ctx, 'test_exit_code'), "Core should not have test_exit_code attribute"

    def test_domain_fields_only_in_metadata(self):
        """Verify domain fields exist only in QAMetadata container.
        
        After migration, all PHP-specific tracking must be in metadata.
        """
        from unittest.mock import MagicMock
        
        mock_runner = MagicMock()
        php_file = Path("/test/path.php")
        
        metadata = QAMetadata(php_file=php_file)
        
        ctx = PipelineContext[QAMetadata](
            runner=mock_runner,
            plan=Path("plan.md"),
            run_dir=Path("./run"),
            metadata=metadata
        )
        
        # Domain fields accessible via metadata only
        assert ctx.metadata.php_file == php_file
        
        # Direct access should fail (AttributeError from slots)
        with pytest.raises(AttributeError):
            _ = ctx.php_file

    def test_slots_enforce_domain_isolation(self):
        """Verify __slots__ prevents adding domain fields at runtime.
        
        This is the primary defense against accidental domain leakage.
        """
        from unittest.mock import MagicMock
        
        mock_runner = MagicMock()
        metadata = QAMetadata()
        
        ctx = PipelineContext[QAMetadata](
            runner=mock_runner,
            plan=Path("plan.md"),
            run_dir=Path("./run"),
            metadata=metadata
        )
        
        # Valid core field update should work
        ctx.total_loops = 5
        assert ctx.total_loops == 5
        
        # Domain field assignment should raise AttributeError
        with pytest.raises(AttributeError):
            ctx.php_file = Path("bar.php")
        
        with pytest.raises(AttributeError):
            ctx.rel_path = "src/Bar.php"

    def test_metadata_to_dict_includes_all_domain_fields(self):
        """Verify QAMetadata serialization includes all domain fields.
        
        Checkpoint persistence must capture all QA-specific state.
        """
        metadata = QAMetadata(
            php_file=Path("/test.php"),
            rel_path="src/Test.php",
            rel_noext="src/Test",
            test_exit_code=0,
            analysis_file=Path("analysis.md"),
            unit_log_override=Path("unit.log"),
            kernel_log_override=Path("kernel.log")
        )
        
        metadata_dict = metadata.to_dict()
        
        # All domain fields must be serializable
        assert "php_file" in metadata_dict
        assert "rel_path" in metadata_dict
        assert "test_exit_code" in metadata_dict
        assert "analysis_file" in metadata_dict
        assert "unit_log_override" in metadata_dict
        assert "kernel_log_override" in metadata_dict

    def test_context_to_dict_excludes_domain_from_top_level(self):
        """Verify PipelineContext.to_dict() doesn't leak domain fields.
        
        Checkpoint format must keep core and domain data separate.
        """
        from unittest.mock import MagicMock
        
        mock_runner = MagicMock()
        metadata = QAMetadata(php_file=Path("/test.php"))
        
        ctx = PipelineContext[QAMetadata](
            runner=mock_runner,
            plan=Path("plan.md"),
            run_dir=Path("./run"),
            metadata=metadata
        )
        
        ctx_dict = ctx.to_dict()
        
        # Core fields present at top level
        assert "plan" in ctx_dict
        assert "run_dir" in ctx_dict
        
        # Domain fields NOT at top level (only in metadata section)
        assert "php_file" not in ctx_dict
        assert "rel_path" not in ctx_dict
        
        # Metadata contains domain data separately
        assert "metadata" in ctx_dict
        assert isinstance(ctx_dict["metadata"], dict)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])