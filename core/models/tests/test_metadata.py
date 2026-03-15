import pytest


class TestMetadataCreation:
    """AC-00.1: Metadata dataclass creation and frozen immutability."""

    def test_metadata_creation(self) -> None:
        """Test basic instantiation."""
        from opencode_pipelines.core.models.metadata import ResultMetadata

        meta = ResultMetadata()
        assert meta.get("nonexistent") is None

    def test_metadata_replace(self) -> None:
        """Test immutable replacement pattern."""
        from opencode_pipelines.core.models.metadata import ResultMetadata

        meta1 = ResultMetadata()
        meta2 = meta1.replace(_data={**meta1._data, "key": "value"})
        assert meta2.get_str("key") == "value"
        assert meta1.get_str("key", "") == ""  # Original unchanged


class TestMetadataErrorTracking:
    """AC-01: Metadata error_history and last_error fields for pipeline inspection."""

    def test_metadata_default_error_fields(self) -> None:
        """Test that metadata has default empty error_history and None last_error."""
        from opencode_pipelines.core.models.metadata import ResultMetadata

        meta = ResultMetadata()
        assert meta.error_history == []
        assert meta.last_error is None

    def test_metadata_replace_with_last_error(self) -> None:
        """Test setting last_error via replace()."""
        from opencode_pipelines.core.models.error import Error, ErrorCategory
        from opencode_pipelines.core.models.metadata import ResultMetadata

        error = Error(
            category=ErrorCategory.STEP_EXECUTION_ERROR,
            message="Test failure"
        )
        
        meta1 = ResultMetadata()
        meta2 = meta1.replace(last_error=error)
        
        assert meta2.last_error is error
        assert meta1.last_error is None  # Original unchanged

    def test_metadata_replace_with_error_history(self) -> None:
        """Test replacing entire error_history via replace()."""
        from opencode_pipelines.core.models.error import Error, ErrorCategory
        from opencode_pipelines.core.models.metadata import ResultMetadata

        error1 = Error(
            category=ErrorCategory.STEP_EXECUTION_ERROR,
            message="First error"
        )
        error2 = Error(
            category=ErrorCategory.PIPELINE_CONFIG_ERROR,
            message="Second error"
        )
        
        meta1 = ResultMetadata()
        new_history = [error1, error2]
        meta2 = meta1.replace(error_history=new_history)
        
        assert len(meta2.error_history) == 2
        assert meta2.error_history[0] is error1
        assert meta2.error_history[1] is error2

    def test_metadata_replace_preserves_error_fields(self) -> None:
        """Test that replace() preserves error fields when not explicitly changed."""
        from opencode_pipelines.core.models.error import Error, ErrorCategory
        from opencode_pipelines.core.models.metadata import ResultMetadata

        error = Error(
            category=ErrorCategory.STEP_EXECUTION_ERROR,
            message="Test failure"
        )
        
        meta1 = ResultMetadata(last_error=error)
        meta2 = meta1.replace(_data={**meta1._data, "key": "value"})
        
        assert meta2.last_error is error  # Preserved
        assert len(meta2.error_history) == 0  # Preserved

    def test_metadata_replace_overwrites_error_fields(self) -> None:
        """Test that replace() can overwrite error fields when explicitly provided."""
        from opencode_pipelines.core.models.error import Error, ErrorCategory
        from opencode_pipelines.core.models.metadata import ResultMetadata

        error1 = Error(
            category=ErrorCategory.STEP_EXECUTION_ERROR,
            message="First error"
        )
        error2 = Error(
            category=ErrorCategory.PIPELINE_CONFIG_ERROR,
            message="Second error"
        )
        
        meta1 = ResultMetadata(last_error=error1)
        meta2 = meta1.replace(last_error=error2)
        
        assert meta2.last_error is error2  # Overwritten
        assert meta2.last_error is not error1  # Not the original

    def test_metadata_from_dict_ignores_error_fields(self) -> None:
        """Test that from_dict() doesn't set error fields (they're dataclass fields)."""
        from opencode_pipelines.core.models.metadata import ResultMetadata

        data = {"count": 42, "name": "test"}
        meta = ResultMetadata.from_dict(data)
        
        assert meta.get_int("count") == 42
        assert meta.error_history == []  # Default empty
        assert meta.last_error is None  # Default None


class TestTypedAccessors:
    """AC-00.2: Typed accessors with type safety."""

    def test_get_str_success(self) -> None:
        """Test successful string retrieval."""
        from opencode_pipelines.core.models.metadata import ResultMetadata

        meta = ResultMetadata()
        meta = meta.replace(_data={**meta._data, "name": "test"})
        assert meta.get_str("name") == "test"

    def test_get_str_type_error(self) -> None:
        """Test TypeError when value is not string."""
        from opencode_pipelines.core.models.metadata import ResultMetadata

        meta = ResultMetadata()
        meta = meta.replace(_data={**meta._data, "count": 42})
        with pytest.raises(TypeError, match="Expected str for 'count'"):
            meta.get_str("count")

    def test_get_int_success(self) -> None:
        """Test successful integer retrieval."""
        from opencode_pipelines.core.models.metadata import ResultMetadata

        meta = ResultMetadata()
        meta = meta.replace(_data={**meta._data, "count": 42})
        assert meta.get_int("count") == 42

    def test_get_bool_success(self) -> None:
        """Test successful boolean retrieval."""
        from opencode_pipelines.core.models.metadata import ResultMetadata

        meta = ResultMetadata()
        meta = meta.replace(_data={**meta._data, "flag": True})
        assert meta.get_bool("flag") is True


class TestSerialization:
    """AC-00.3: Serialization support."""

    def test_to_dict_returns_copy(self) -> None:
        """Test that to_dict returns a copy."""
        from opencode_pipelines.core.models.metadata import ResultMetadata

        meta = ResultMetadata()
        meta = meta.replace(_data={**meta._data, "key": "value"})
        data = meta.to_dict()
        assert data == {"key": "value"}
        data["key"] = "modified"  # Modify copy
        assert meta.get_str("key") == "value"  # Original unchanged

    def test_from_dict_roundtrip(self) -> None:
        """Test from_dict creates instance correctly."""
        from opencode_pipelines.core.models.metadata import ResultMetadata

        data = {"count": 42, "name": "test"}
        meta = ResultMetadata.from_dict(data)
        assert meta.get_int("count") == 42
        assert meta.get_str("name") == "test"
