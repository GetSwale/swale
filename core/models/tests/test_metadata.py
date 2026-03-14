import pytest


class TestMetadataCreation:
    """AC-00.1: Metadata dataclass creation and frozen immutability."""

    def test_metadata_creation(self) -> None:
        """Test basic instantiation."""
        from opencode_pipelines.core.models.metadata import Metadata

        meta = Metadata()
        assert meta.get("nonexistent") is None

    def test_metadata_replace(self) -> None:
        """Test immutable replacement pattern."""
        from opencode_pipelines.core.models.metadata import Metadata

        meta1 = Metadata()
        meta2 = meta1.replace(_data={**meta1._data, "key": "value"})
        assert meta2.get_str("key") == "value"
        assert meta1.get_str("key", "") == ""  # Original unchanged


class TestTypedAccessors:
    """AC-00.2: Typed accessors with type safety."""

    def test_get_str_success(self) -> None:
        """Test successful string retrieval."""
        from opencode_pipelines.core.models.metadata import Metadata

        meta = Metadata()
        meta = meta.replace(_data={**meta._data, "name": "test"})
        assert meta.get_str("name") == "test"

    def test_get_str_type_error(self) -> None:
        """Test TypeError when value is not string."""
        from opencode_pipelines.core.models.metadata import Metadata

        meta = Metadata()
        meta = meta.replace(_data={**meta._data, "count": 42})
        with pytest.raises(TypeError, match="Expected str for 'count'"):
            meta.get_str("count")

    def test_get_int_success(self) -> None:
        """Test successful integer retrieval."""
        from opencode_pipelines.core.models.metadata import Metadata

        meta = Metadata()
        meta = meta.replace(_data={**meta._data, "count": 42})
        assert meta.get_int("count") == 42

    def test_get_bool_success(self) -> None:
        """Test successful boolean retrieval."""
        from opencode_pipelines.core.models.metadata import Metadata

        meta = Metadata()
        meta = meta.replace(_data={**meta._data, "flag": True})
        assert meta.get_bool("flag") is True


class TestSerialization:
    """AC-00.3: Serialization support."""

    def test_to_dict_returns_copy(self) -> None:
        """Test that to_dict returns a copy."""
        from opencode_pipelines.core.models.metadata import Metadata

        meta = Metadata()
        meta = meta.replace(_data={**meta._data, "key": "value"})
        data = meta.to_dict()
        assert data == {"key": "value"}
        data["key"] = "modified"  # Modify copy
        assert meta.get_str("key") == "value"  # Original unchanged

    def test_from_dict_roundtrip(self) -> None:
        """Test from_dict creates instance correctly."""
        from opencode_pipelines.core.models.metadata import Metadata

        data = {"count": 42, "name": "test"}
        meta = Metadata.from_dict(data)
        assert meta.get_int("count") == 42
        assert meta.get_str("name") == "test"
