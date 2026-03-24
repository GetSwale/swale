"""Tests for core data structures: Priority enum and dataclasses."""

from pathlib import Path


class TestPriorityEnum:
    """AC-00.1: Priority Enum with Ordering Semantics."""

    def test_priority_high_less_than_medium(self) -> None:
        """HIGH priority should be less than MEDIUM (processed first)."""
        from opencode_pipelines.core.models import Priority

        assert Priority.HIGH < Priority.MEDIUM
        assert Priority.HIGH < Priority.LOW
        assert Priority.MEDIUM < Priority.LOW

    def test_priority_equality(self) -> None:
        """Same priority values should be equal."""
        from opencode_pipelines.core.models import Priority

        assert Priority("high") == Priority.HIGH
        assert Priority("medium") == Priority.MEDIUM
        assert Priority("low") == Priority.LOW

    def test_priority_not_equal(self) -> None:
        """Different priority values should not be equal."""
        from opencode_pipelines.core.models import Priority

        assert Priority.HIGH != Priority.MEDIUM
        assert Priority.HIGH != Priority.LOW
        assert Priority.MEDIUM != Priority.LOW

    def test_priority_greater_than_or_equal(self) -> None:
        """Test >= operator works correctly."""
        from opencode_pipelines.core.models import Priority

        assert Priority.MEDIUM >= Priority.HIGH
        assert Priority.LOW >= Priority.MEDIUM
        assert Priority.LOW >= Priority.HIGH
        assert Priority.HIGH >= Priority.HIGH


class TestFileEntry:
    """AC-00.2: FileEntry Dataclass with Immutability Pattern."""

    def test_fileentry_with_retry_count_returns_new_instance(self) -> None:
        """with_retry_count() should return new instance, not modify original."""
        from opencode_pipelines.core.models import FileEntry, Priority

        entry = FileEntry(path=Path("test.py"), priority=Priority.HIGH, retry_count=0)
        new_entry = entry.with_retry_count(1)

        assert new_entry.retry_count == 1
        assert entry.retry_count == 0  # Original unchanged
        assert new_entry is not entry  # Different instances

    def test_fileentry_default_retry_count(self) -> None:
        """FileEntry should default retry_count to 0."""
        from opencode_pipelines.core.models import FileEntry, Priority

        entry = FileEntry(path=Path("test.py"), priority=Priority.HIGH)
        assert entry.retry_count == 0

    def test_fileentry_with_retry_count_preserves_other_fields(self) -> None:
        """with_retry_count() should preserve path and priority."""
        from opencode_pipelines.core.models import FileEntry, Priority

        original = FileEntry(
            path=Path("original.py"), priority=Priority.MEDIUM, retry_count=0
        )
        updated = original.with_retry_count(5)

        assert updated.path == Path("original.py")
        assert updated.priority == Priority.MEDIUM
        assert updated.retry_count == 5


class TestFixResult:
    """AC-00.3: FixResult Dataclass for Nested Dependency Discovery."""

    def test_fixresult_default_values(self) -> None:
        """FixResult should have correct default values."""
        from opencode_pipelines.core.models import FixResult

        result = FixResult(success=True)

        assert result.success is True
        assert result.requires_nested_fix is False
        assert result.dependency_file is None
        assert result.rollback_needed is False
        assert result.error_count == 0

    def test_fixresult_all_fields(self) -> None:
        """FixResult should accept all fields."""
        from opencode_pipelines.core.models import FixResult

        result = FixResult(
            success=True,
            requires_nested_fix=True,
            dependency_file=Path("dep.py"),
            rollback_needed=False,
            error_count=3,
        )

        assert result.success is True
        assert result.requires_nested_fix is True
        assert result.dependency_file == Path("dep.py")
        assert result.rollback_needed is False
        assert result.error_count == 3

    def test_fixresult_success_false_defaults(self) -> None:
        """FixResult with success=False should still have correct defaults."""
        from opencode_pipelines.core.models import FixResult

        result = FixResult(success=False)

        assert result.success is False
        assert result.requires_nested_fix is False
        assert result.dependency_file is None
        assert result.rollback_needed is False
        assert result.error_count == 0


class TestDependencyResolverResult:
    """AC-00.4: DependencyResolverResult Dataclass."""

    def test_dependency_resolver_result_required_fields(self) -> None:
        """All fields should be required."""
        from opencode_pipelines.core.models import DependencyResolverResult

        result = DependencyResolverResult(
            files_processed=[Path("a.py")],
            dependencies_discovered=[Path("b.py")],
            errors_resolved=5,
        )

        assert len(result.files_processed) == 1
        assert len(result.dependencies_discovered) == 1
        assert result.errors_resolved == 5

    def test_dependency_resolver_result_empty_lists(self) -> None:
        """DependencyResolverResult should accept empty lists."""
        from opencode_pipelines.core.models import DependencyResolverResult

        result = DependencyResolverResult(
            files_processed=[],
            dependencies_discovered=[],
            errors_resolved=0,
        )

        assert len(result.files_processed) == 0
        assert len(result.dependencies_discovered) == 0
        assert result.errors_resolved == 0

    def test_dependency_resolver_result_multiple_files(self) -> None:
        """DependencyResolverResult should handle multiple files."""
        from opencode_pipelines.core.models import DependencyResolverResult

        result = DependencyResolverResult(
            files_processed=[Path("a.py"), Path("b.py"), Path("c.py")],
            dependencies_discovered=[Path("dep1.py"), Path("dep2.py")],
            errors_resolved=10,
        )

        assert len(result.files_processed) == 3
        assert len(result.dependencies_discovered) == 2
        assert result.errors_resolved == 10
