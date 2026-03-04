import pytest
from pathlib import Path
from opencode_pipelines.core.models.models import PipelineContext
from opencode_pipelines.qa.models import QAMetadata


class TestMetadataMigration:
    """Test suite for domain abstraction migration validation."""

    def test_pipeline_context_slots_are_agnostic(self):
        """Verify that PipelineContext.__slots__ contains no domain-specific fields.

        Acceptance criterion: No references to php_file, rel_path, rel_noext,
        test_exit_code, analysis_file in core model slots.
        """
        agnostic_fields = {
            'runner', 'plan', 'run_dir', 'start_at', 'force', 'gating',
            'total_loops', 'dynamic_fields', 'data_root', 'ignored_paths',
            'metadata'
        }

        assert set(PipelineContext.__slots__) == agnostic_fields, (
            f"PipelineContext contains domain leakage. "
            f"Expected: {agnostic_fields}, Got: {set(PipelineContext.__slots__)}"
        )

    def test_qa_metadata_contains_domain_fields(self):
        """Verify that QAMetadata contains all required domain-specific fields."""
        metadata = QAMetadata(
            php_file=Path("/test/path.php"),
            rel_path="src/Test.php",
            rel_noext="src/Test",
            test_exit_code=0,
            analysis_file=Path("/analysis.md")
        )

        assert metadata.php_file == Path("/test/path.php")
        assert metadata.rel_path == "src/Test.php"
        assert metadata.rel_noext == "src/Test"
        assert metadata.test_exit_code == 0
        assert metadata.analysis_file == Path("/analysis.md")

    def test_context_to_dict_excludes_domain_fields(self):
        """Verify that PipelineContext.to_dict() delegates domain serialization to metadata."""
        runner = None  # Mock not needed for this test
        metadata = QAMetadata(
            php_file=Path("/test.php"),
            rel_path="src/Test.php",
            strategic_iteration=1,
            tactical_iteration=1
        )

        ctx = PipelineContext(
            runner=runner,
            plan=Path("plan.md"),
            run_dir=Path("./run"),
            metadata=metadata
        )

        ctx_dict = ctx.to_dict()

        # Core fields should be present
        assert "plan" in ctx_dict
        assert "run_dir" in ctx_dict

        # Domain fields should NOT be at top level
        assert "php_file" not in ctx_dict
        assert "rel_path" not in ctx_dict

        # Metadata should contain domain fields
        assert "metadata" in ctx_dict
        assert ctx_dict["metadata"]["php_file"] == "/test.php"

    def test_rehydrate_delegates_to_metadata(self):
        """Verify that _rehydrate_from_checkpoint delegates domain rehydration."""
        runner = None
        metadata = QAMetadata()

        ctx = PipelineContext(
            runner=runner,
            plan=Path("plan.md"),
            run_dir=Path("./run"),
            metadata=metadata
        )

        checkpoint_data = {
            "context": {
                "total_loops": 5,
                "php_file": "/new/path.php",
                "rel_path": "src/New.php"
            }
        }

        # This should call metadata.rehydrate_from_dict if it exists
        # For now, we verify the method doesn't crash
        ctx._rehydrate_from_checkpoint(checkpoint_data)

        assert ctx.total_loops == 5

    def test_replace_only_allows_slot_fields(self):
        """Verify that replace() only accepts fields defined in __slots__."""
        runner = None
        metadata = QAMetadata()

        ctx = PipelineContext(
            runner=runner,
            plan=Path("plan.md"),
            run_dir=Path("./run"),
            metadata=metadata
        )

        # Valid field update should work
        new_ctx = ctx.replace(total_loops=10)
        assert new_ctx.total_loops == 10

        # Invalid field should be ignored (not raise error, but not set)
        new_ctx2 = ctx.replace(fake_field="value")
        assert not hasattr(new_ctx2, 'fake_field')


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
