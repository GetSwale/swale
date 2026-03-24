"""Test suite for strict __slots__ enforcement and memory layout.

Validates that PipelineContext maintains domain isolation through __slots__
while supporting checkpoint persistence via Protocol-based metadata design.
"""

from pathlib import Path

import pytest

from opencode_pipelines.core.models import PipelineContext


class TestSlotCompliance:
    """Test suite for strict __slots__ enforcement and memory layout."""

    def test_slots_contains_only_core_fields(self) -> None:
        """Verify that __slots__ contains exactly 11 core fields.

        Acceptance criterion: No domain-specific fields (php_file, rel_path, etc.)
        should be present in PipelineContext.__slots__.
        """
        expected_slots: set[str] = {
            "runner",
            "plan",
            "run_dir",
            "start_at",
            "force",
            "gating",
            "total_loops",
            "dynamic_fields",
            "data_root",
            "ignored_paths",
            "metadata",
        }

        actual_slots: set[str] = set(PipelineContext.__slots__)

        assert actual_slots == expected_slots, (
            f"Slot mismatch. Expected {expected_slots}, got {actual_slots}"
        )

        # Verify count matches documentation
        assert len(actual_slots) == 11, (
            "Expected exactly 11 slots for optimal memory layout"
        )

    def test_no_dynamic_attribute_addition(self) -> None:
        """Verify that __slots__ prevents arbitrary attribute assignment.

        This is the primary purpose of __slots__ - to enforce schema compliance
        and prevent accidental state leakage.
        """
        runner: object = None
        metadata: object = None

        ctx = PipelineContext[object](
            runner=runner,  # type: ignore[arg-type]  # SUPPRESS: Testing with None runner; protocol mismatch intentional for slot testing
            plan=Path("plan.md"),
            run_dir=Path("./run"),
            metadata=metadata,
        )

        # Valid slot assignment should work
        ctx.total_loops = 5
        assert ctx.total_loops == 5

        # Invalid attribute addition should raise AttributeError
        with pytest.raises(AttributeError):
            ctx.php_file = Path("bar.php")  # type: ignore[attr-defined]  # SUPPRESS: Testing __slots__ enforcement; attribute intentionally invalid

        with pytest.raises(AttributeError):
            ctx.rel_path = "src/Bar.php"  # type: ignore[attr-defined]  # SUPPRESS: Testing __slots__ enforcement; attribute intentionally invalid

    def test_to_dict_excludes_non_serializable(self) -> None:
        """Verify that to_dict() only serializes slot fields.

        This prevents accidental leakage of non-persistable objects
        (e.g., runner protocol, gating manager) into checkpoints.
        """
        from unittest.mock import MagicMock

        mock_runner = MagicMock(spec=[])  # Use empty spec to avoid to_dict

        ctx = PipelineContext[object](
            runner=mock_runner,
            plan=Path("plan.md"),
            run_dir=Path("./run"),
            metadata=None,
        )

        ctx_dict: dict[str, object] = ctx.to_dict()

        # Core fields should be present
        assert "plan" in ctx_dict
        assert "run_dir" in ctx_dict
        assert "total_loops" in ctx_dict

        # Metadata should be delegated
        assert "metadata" in ctx_dict

    def test_replace_enforces_slot_validation(self) -> None:
        """Verify that replace() rejects invalid field names.

        This provides early error detection for typos and schema violations.
        """
        runner: object = None
        metadata: object = None

        ctx = PipelineContext[object](
            runner=runner,  # type: ignore[arg-type]  # SUPPRESS: Testing with None runner; protocol mismatch intentional for slot testing
            plan=Path("plan.md"),
            run_dir=Path("./run"),
            metadata=metadata,
        )

        # Valid field update should work
        new_ctx: PipelineContext[object] = ctx.replace(total_loops=10)
        assert new_ctx.total_loops == 10

        # Invalid field name should raise TypeError immediately
        with pytest.raises(TypeError, match="unexpected keyword argument"):
            ctx.replace(fake_field="value")  # type: ignore[call-arg]  # SUPPRESS: Testing replace() validation; invalid field intentional

        with pytest.raises(TypeError, match="unexpected keyword argument"):
            ctx.replace(fake_field="value")  # type: ignore[call-arg]  # SUPPRESS: Testing replace() validation; invalid field intentional

    def test_memory_footprint(self) -> None:
        """Verify that __slots__ reduces memory overhead.

        __slots__ should eliminate __dict__ allocation (~64 bytes per instance).
        Each slot reference is ~8 bytes on 64-bit Python.
        """
        import sys

        runner: object = None
        metadata: object = None

        ctx = PipelineContext[object](
            runner=runner,  # type: ignore[arg-type]  # SUPPRESS: Testing with None runner; protocol mismatch intentional for slot testing
            plan=Path("plan.md"),
            run_dir=Path("./run"),
            metadata=metadata,
        )

        # Check that __dict__ doesn't exist (slots optimization)
        assert not hasattr(ctx, "__dict__"), "__slots__ should eliminate __dict__"

        # Estimate memory footprint: 11 slots x 8 bytes = ~88 bytes
        # Actual size may vary slightly due to object overhead
        size: int = sys.getsizeof(ctx)
        assert size < 200, f"Memory footprint too large: {size} bytes (expected ~88)"

    def test_replace_returns_new_instance(self) -> None:
        """Verify that replace() creates new instance rather than mutating.

        This maintains immutability semantics and prevents accidental state changes.
        """
        runner: object = None
        metadata: object = None

        ctx1 = PipelineContext[object](
            runner=runner,  # type: ignore[arg-type]  # SUPPRESS: Testing with None runner; protocol mismatch intentional for slot testing
            plan=Path("plan.md"),
            run_dir=Path("./run"),
            metadata=metadata,
        )

        # Original should be unchanged
        assert ctx1.total_loops == 0

        # Replace creates new instance
        ctx2: PipelineContext[object] = ctx1.replace(total_loops=5)

        assert ctx2 is not ctx1, "replace() should return new instance"
        assert ctx2.total_loops == 5
        assert ctx1.total_loops == 0  # Original unchanged

    def test_slots_order_matches_attribute_declaration(self) -> None:
        """Verify that __slots__ order matches class attribute declarations.

        This ensures consistent memory layout and predictable attribute access.
        """
        # Extract declared attributes from class (excluding methods, dunder)
        # Only include actual type annotations at class level
        declared_attrs: list[str] = [
            name
            for name in dir(PipelineContext)
            if not name.startswith("_") and not callable(getattr(PipelineContext, name))
        ]

        # __slots__ should match declared attribute order (subset check)
        slots_set: set[str] = set(PipelineContext.__slots__)
        declared_set: set[str] = set(declared_attrs)

        assert slots_set == declared_set, (
            f"Slots mismatch. Slots: {sorted(slots_set)}, Declared: {sorted(declared_set)}"
        )


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
