"""Tests for domain abstraction and context isolation.

Validates that core PipelineContext remains decoupled from domain implementations
while supporting checkpoint rehydration through Protocol-based metadata design.
"""

import pytest
from pathlib import Path
from typing import Any
from opencode_pipelines.core.models import PipelineContext


class TestDomainAbstraction:
    """Test suite verifying complete separation of core and domain logic.
    
    These tests ensure that the core PipelineContext remains completely
    domain-agnostic and cannot be used to store or access domain-specific
    fields like php_file, rel_path, etc.
    """

    def test_core_context_has_no_domain_fields(self) -> None:
        """Verify PipelineContext does not accept domain-specific parameters."""
        from unittest.mock import MagicMock
        
        mock_runner = MagicMock()
        metadata: Any = None
        
        # Should work with core-only parameters
        ctx = PipelineContext[Any](
            runner=mock_runner,
            plan=Path("plan.md"),
            run_dir=Path("./run"),
            metadata=metadata
        )
        
        # Verify domain fields are NOT direct attributes
        assert not hasattr(ctx, 'php_file'), "Core should not have php_file attribute"
        assert not hasattr(ctx, 'rel_path'), "Core should not have rel_path attribute"
        assert not hasattr(ctx, 'test_exit_code'), "Core should not have test_exit_code attribute"

    def test_domain_fields_only_in_metadata(self) -> None:
        """Verify domain fields exist only in metadata container.
        
        After migration, all PHP-specific tracking must be in metadata.
        """
        from unittest.mock import MagicMock
        
        mock_runner = MagicMock()
        php_file = Path("/test/path.php")
        
        # Create a simple mock metadata object with domain fields
        class MockMetadata:
            def __init__(self) -> None:
                self.php_file = php_file
        
        metadata = MockMetadata()
        
        ctx = PipelineContext[Any](
            runner=mock_runner,
            plan=Path("plan.md"),
            run_dir=Path("./run"),
            metadata=metadata
        )
        
        # Domain fields accessible via metadata only
        assert ctx.metadata.php_file == php_file
        
        # Direct access should fail (AttributeError from slots)
        with pytest.raises(AttributeError):
            _ = ctx.php_file  # type: ignore[attr-defined]

    def test_slots_enforce_domain_isolation(self) -> None:
        """Verify __slots__ prevents adding domain fields at runtime.
        
        This is the primary defense against accidental domain leakage.
        """
        from unittest.mock import MagicMock
        
        mock_runner = MagicMock()
        metadata: Any = None
        
        ctx = PipelineContext[Any](
            runner=mock_runner,
            plan=Path("plan.md"),
            run_dir=Path("./run"),
            metadata=metadata
        )
        
        # Valid core field update should work
        ctx.total_loops = 5
        assert ctx.total_loops == 5
        
        # Domain field assignment should raise AttributeError (slots prevent this)
        with pytest.raises(AttributeError):
            ctx.php_file = Path("bar.php")  # type: ignore[attr-defined]
        
        with pytest.raises(AttributeError):
            ctx.rel_path = "src/Bar.php"  # type: ignore[attr-defined]

    def test_context_to_dict_excludes_domain_from_top_level(self) -> None:
        """Verify PipelineContext.to_dict() doesn't leak domain fields.
        
        Checkpoint format must keep core and domain data separate.
        """
        from unittest.mock import MagicMock
        
        mock_runner = MagicMock()
        
        # Create a simple mock metadata object with domain fields
        class MockMetadata:
            def __init__(self) -> None:
                self.php_file = Path("/test.php")
            
            def to_dict(self) -> dict[str, Any]:
                return {"php_file": "/test.php"}
        
        metadata = MockMetadata()
        
        ctx = PipelineContext[Any](
            runner=mock_runner,
            plan=Path("plan.md"),
            run_dir=Path("./run"),
            metadata=metadata
        )
        
        ctx_dict: dict[str, Any] = ctx.to_dict()
        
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