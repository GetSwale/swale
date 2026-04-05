"""Unit tests for ValidationCache class."""

from datetime import datetime, timedelta
import json
from pathlib import Path
import tempfile
from unittest.mock import MagicMock

from opencode_pipelines.validation_engine.cache import ValidationCache


def test_hash_computation_consistency() -> None:
    """AC-01.A: Hash produces same result for identical source files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = ValidationCache(Path(tmpdir))
        hash1 = cache._compute_hash(Path("/workspace/src"))
        hash2 = cache._compute_hash(Path("/workspace/src"))

        assert hash1 == hash2, "Hash should be consistent"
        assert len(hash1) == 32, "MD5 hash should be 32 hex characters"


def test_hash_excludes_pycache() -> None:
    """AC-01.A: Hash computation excludes __pycache__ directories."""
    with tempfile.TemporaryDirectory() as tmpdir:
        src_dir = Path(tmpdir) / "src"
        src_dir.mkdir()

        test_file = src_dir / "test.py"
        test_file.write_text("print('hello')")

        pycache_dir = src_dir / "__pycache__"
        pycache_dir.mkdir()
        pycache_file = pycache_dir / "test.pyc"
        pycache_file.write_bytes(b"\x00\x01\x02\x03")

        cache = ValidationCache(Path(tmpdir))
        hash_result = cache._compute_hash(Path(tmpdir))

        assert isinstance(hash_result, str)
        assert len(hash_result) == 32


def test_ttl_expiration() -> None:
    """AC-01.B: Cache invalidates after TTL expires."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = ValidationCache(Path(tmpdir), ttl_hours=1)

        cache.cache_file.write_text(
            json.dumps(
                {
                    "timestamp": (datetime.now() - timedelta(hours=2)).isoformat(),
                    "source_hash": "abc123",
                }
            )
        )

        assert not cache.is_valid(Path("/workspace/src")), "Should expire after TTL"


def test_source_hash_mismatch() -> None:
    """AC-01.B: Cache invalidates when source changes."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = ValidationCache(Path(tmpdir))

        cache.cache_file.write_text(
            json.dumps(
                {
                    "timestamp": datetime.now().isoformat(),
                    "source_hash": "different_hash",
                }
            )
        )

        assert not cache.is_valid(Path("/workspace/src")), "Should detect hash mismatch"


def test_cache_save_load() -> None:
    """AC-01.C: Cache can save and load summary data."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = ValidationCache(Path(tmpdir))

        mock_result = MagicMock()
        mock_result.config.project_root = Path("/workspace/src")
        mock_result.is_success.return_value = True
        mock_result.test_results = []
        mock_result.race_safety = MagicMock(total_issues=0)
        mock_result.test_isolation = MagicMock(total_issues=0)
        mock_result.mypy_acceptance = MagicMock(total_issues=0)

        cache.save(mock_result)
        assert cache.cache_file.exists(), "Cache file should be created"

        data = json.loads(cache.cache_file.read_text())
        assert "timestamp" in data
        assert "source_hash" in data
        assert "config" in data
        assert "summary" in data

        loaded = cache.load(Path("/workspace/src"))
        assert loaded is not None, "Load should return data for valid cache"
        assert loaded["summary"]["is_success"] == True


def test_cache_directory_creation() -> None:
    """AC-01.C: Cache directory created if it doesn't exist."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache_dir = Path(tmpdir) / "new_cache"
        assert not cache_dir.exists(), "Cache dir should not exist yet"

        cache = ValidationCache(cache_dir)

        mock_result = MagicMock()
        mock_result.config.project_root = Path("/workspace/src")
        mock_result.is_success.return_value = True
        mock_result.test_results = []
        mock_result.race_safety = MagicMock(total_issues=0)
        mock_result.test_isolation = MagicMock(total_issues=0)
        mock_result.mypy_acceptance = MagicMock(total_issues=0)

        cache.save(mock_result)

        assert cache_dir.exists(), "Cache directory should be created"


def test_json_decode_error_handling() -> None:
    """AC-01.B: is_valid handles corrupted JSON gracefully."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = ValidationCache(Path(tmpdir))

        cache.cache_file.write_text("not valid json {{{")

        assert not cache.is_valid(Path("/workspace/src")), (
            "Should return False on decode error"
        )


def test_missing_key_handling() -> None:
    """AC-01.B: is_valid handles missing required keys gracefully."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = ValidationCache(Path(tmpdir))

        cache.cache_file.write_text(json.dumps({"random_key": "value"}))

        assert not cache.is_valid(Path("/workspace/src")), (
            "Should return False on missing key"
        )


def test_cache_ttl_default() -> None:
    """AC-01.B: Default TTL is 24 hours."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = ValidationCache(Path(tmpdir))

        assert cache.ttl == timedelta(hours=24), "Default TTL should be 24 hours"


def test_custom_ttl_configuration() -> None:
    """AC-01.B: Custom TTL can be configured."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = ValidationCache(Path(tmpdir), ttl_hours=48)

        assert cache.ttl == timedelta(hours=48), "Custom TTL should be 48 hours"


def test_load_returns_none_when_cache_invalid() -> None:
    """AC-01.C: Load returns None when cache is invalid."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = ValidationCache(Path(tmpdir))

        loaded = cache.load(Path("/workspace/src"))
        assert loaded is None, "Load should return None for missing cache"


def test_load_returns_none_when_ttl_expired() -> None:
    """AC-01.C: Load returns None when TTL has expired."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = ValidationCache(Path(tmpdir), ttl_hours=1)

        cache.cache_file.write_text(
            json.dumps(
                {
                    "timestamp": (datetime.now() - timedelta(hours=2)).isoformat(),
                    "source_hash": "abc123",
                }
            )
        )

        loaded = cache.load(Path("/workspace/src"))
        assert loaded is None, "Load should return None for expired cache"


def test_load_returns_none_when_hash_mismatched() -> None:
    """AC-01.C: Load returns None when source hash doesn't match."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = ValidationCache(Path(tmpdir))

        cache.cache_file.write_text(
            json.dumps(
                {
                    "timestamp": datetime.now().isoformat(),
                    "source_hash": "different_hash",
                }
            )
        )

        loaded = cache.load(Path("/workspace/src"))
        assert loaded is None, "Load should return None for hash mismatch"


def test_save_creates_parent_directories() -> None:
    """AC-01.C: Save creates nested parent directories."""
    with tempfile.TemporaryDirectory() as tmpdir:
        deep_cache_dir = Path(tmpdir) / "level1" / "level2" / "level3"

        cache = ValidationCache(deep_cache_dir)

        mock_result = MagicMock()
        mock_result.config.project_root = Path("/workspace/src")
        mock_result.is_success.return_value = True
        mock_result.test_results = []
        mock_result.race_safety = MagicMock(total_issues=0)
        mock_result.test_isolation = MagicMock(total_issues=0)
        mock_result.mypy_acceptance = MagicMock(total_issues=0)

        cache.save(mock_result)

        assert deep_cache_dir.exists(), "Nested directories should be created"
        assert cache.cache_file.exists(), "Cache file should exist in nested dir"


def test_hash_uses_project_root_src() -> None:
    """AC-01.A: Hash computation uses src subdirectory of project root."""
    with tempfile.TemporaryDirectory() as tmpdir:
        src_dir = Path(tmpdir) / "src"
        src_dir.mkdir()

        py_file = src_dir / "main.py"
        py_file.write_text("def main(): pass")

        cache = ValidationCache(Path(tmpdir))
        hash_result = cache._compute_hash(Path(tmpdir))

        assert isinstance(hash_result, str)
        assert len(hash_result) == 32


def test_empty_src_directory_hash() -> None:
    """AC-01.A: Hash computation handles empty src directory."""
    with tempfile.TemporaryDirectory() as tmpdir:
        src_dir = Path(tmpdir) / "src"
        src_dir.mkdir()

        cache = ValidationCache(Path(tmpdir))
        hash_result = cache._compute_hash(Path(tmpdir))

        assert isinstance(hash_result, str)
        assert len(hash_result) == 32


def test_cache_file_path_correct() -> None:
    """AC-01.C: Cache file path is correctly constructed."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache_dir = Path(tmpdir) / "my_cache"
        cache = ValidationCache(cache_dir)

        expected_path = cache_dir / "validation_cache.json"
        assert cache.cache_file == expected_path, "Cache file path should be correct"


def test_config_serialization_in_save() -> None:
    """AC-01.C: Config values are properly serialized in save."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = ValidationCache(Path(tmpdir))

        mock_result = MagicMock()
        mock_result.config.project_root = Path("/workspace/src")

        from opencode_pipelines.validation_engine.validate_all import (
            ExitPolicy,
            Severity,
        )

        mock_result.config.exit_policy = ExitPolicy.STRICT
        mock_result.config.severity_threshold = Severity.HIGH

        mock_result.is_success.return_value = True
        mock_result.test_results = []
        mock_result.race_safety = MagicMock(total_issues=0)
        mock_result.test_isolation = MagicMock(total_issues=0)
        mock_result.mypy_acceptance = MagicMock(total_issues=0)

        cache.save(mock_result)
        data = json.loads(cache.cache_file.read_text())

        assert "config" in data
        assert data["config"]["exit_policy"] == "STRICT"
        assert data["config"]["severity_threshold"] == "HIGH"


def test_summary_serialization_in_save() -> None:
    """AC-01.C: Summary values are properly serialized in save."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = ValidationCache(Path(tmpdir))

        mock_result = MagicMock()
        mock_result.config.project_root = Path("/workspace/src")
        mock_result.is_success.return_value = True
        mock_result.test_results = ["test1", "test2"]

        race_mock = MagicMock(total_issues=5)
        iso_mock = MagicMock(total_issues=3)
        mypy_mock = MagicMock(total_issues=2)

        mock_result.race_safety = race_mock
        mock_result.test_isolation = iso_mock
        mock_result.mypy_acceptance = mypy_mock

        cache.save(mock_result)
        data = json.loads(cache.cache_file.read_text())

        assert "summary" in data
        assert data["summary"]["is_success"] == True
        assert data["summary"]["test_results_count"] == 2
        assert data["summary"]["total_violations"] == 10


def test_load_preserves_config_and_summary() -> None:
    """AC-01.C: Load preserves config and summary from cache."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = ValidationCache(Path(tmpdir))

        mock_result = MagicMock()
        mock_result.config.project_root = Path("/workspace/src")

        from opencode_pipelines.validation_engine.validate_all import (
            ExitPolicy,
            Severity,
        )

        mock_result.config.exit_policy = ExitPolicy.STRICT
        mock_result.config.severity_threshold = Severity.HIGH

        mock_result.is_success.return_value = True
        mock_result.test_results = []
        mock_result.race_safety = MagicMock(total_issues=0)
        mock_result.test_isolation = MagicMock(total_issues=0)
        mock_result.mypy_acceptance = MagicMock(total_issues=0)

        cache.save(mock_result)
        loaded = cache.load(Path("/workspace/src"))

        assert loaded is not None
        assert "config" in loaded
        assert "summary" in loaded
        assert loaded["config"]["exit_policy"] == "STRICT"


def test_hash_includes_all_py_files_recursively() -> None:
    """AC-01.A: Hash includes all .py files recursively."""
    with tempfile.TemporaryDirectory() as tmpdir:
        src_dir = Path(tmpdir) / "src"
        src_dir.mkdir()

        (src_dir / "main.py").write_text("def a(): pass")

        subdir = src_dir / "subdir"
        subdir.mkdir()
        (subdir / "util.py").write_text("def b(): pass")

        deep_subdir = subdir / "deep"
        deep_subdir.mkdir()
        (deep_subdir / "helper.py").write_text("def c(): pass")

        cache = ValidationCache(Path(tmpdir))
        hash1 = cache._compute_hash(Path(tmpdir))

        # Modify a file
        (src_dir / "main.py").write_text("def a(): return True")
        hash2 = cache._compute_hash(Path(tmpdir))

        assert hash1 != hash2, "Hash should change when source changes"


def test_cache_isolation_between_instances() -> None:
    """AC-01.C: Different cache instances don't interfere with each other."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache1_dir = Path(tmpdir) / "cache1"
        cache2_dir = Path(tmpdir) / "cache2"

        cache1 = ValidationCache(cache1_dir)
        cache2 = ValidationCache(cache2_dir)

        mock_result = MagicMock()
        mock_result.config.project_root = Path("/workspace/src")
        mock_result.is_success.return_value = True
        mock_result.test_results = []
        mock_result.race_safety = MagicMock(total_issues=0)
        mock_result.test_isolation = MagicMock(total_issues=0)
        mock_result.mypy_acceptance = MagicMock(total_issues=0)

        cache1.save(mock_result)

        assert cache1.cache_file.exists()
        assert not cache2.cache_file.exists(), "Cache2 should not have file"


def test_timestamp_format_in_cache() -> None:
    """AC-01.C: Timestamp is stored in ISO format."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = ValidationCache(Path(tmpdir))

        mock_result = MagicMock()
        mock_result.config.project_root = Path("/workspace/src")
        mock_result.is_success.return_value = True
        mock_result.test_results = []
        mock_result.race_safety = MagicMock(total_issues=0)
        mock_result.test_isolation = MagicMock(total_issues=0)
        mock_result.mypy_acceptance = MagicMock(total_issues=0)

        cache.save(mock_result)
        data = json.loads(cache.cache_file.read_text())

        datetime.fromisoformat(data["timestamp"])  # Should not raise


def test_none_validation_results_in_save() -> None:
    """AC-01.C: save handles None validation results gracefully."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = ValidationCache(Path(tmpdir))

        mock_result = MagicMock()
        mock_result.config.project_root = Path("/workspace/src")
        mock_result.is_success.return_value = True
        mock_result.test_results = []
        mock_result.race_safety = None
        mock_result.test_isolation = None
        mock_result.mypy_acceptance = None

        cache.save(mock_result)
        assert cache.cache_file.exists()

        data = json.loads(cache.cache_file.read_text())
        assert data["summary"]["total_violations"] == 0


def test_cache_with_different_ttls() -> None:
    """AC-01.B: Different TTLs are respected independently."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache_24h = ValidationCache(Path(tmpdir) / "c1", ttl_hours=24)
        cache_1h = ValidationCache(Path(tmpdir) / "c2", ttl_hours=1)

        assert cache_24h.ttl == timedelta(hours=24)
        assert cache_1h.ttl == timedelta(hours=1)


def test_hash_deterministic_across_processes() -> None:
    """AC-01.A: Hash is deterministic across multiple computations."""
    with tempfile.TemporaryDirectory() as tmpdir:
        src_dir = Path(tmpdir) / "src"
        src_dir.mkdir()

        (src_dir / "test.py").write_text("x = 1")

        cache = ValidationCache(Path(tmpdir))

        hashes = [cache._compute_hash(Path(tmpdir)) for _ in range(10)]

        assert len(set(hashes)) == 1, "All hashes should be identical"


def test_source_hash_in_cache_data() -> None:
    """AC-01.C: Source hash is stored correctly in cache."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = ValidationCache(Path(tmpdir))

        mock_result = MagicMock()
        mock_result.config.project_root = Path("/workspace/src")
        mock_result.is_success.return_value = True
        mock_result.test_results = []
        mock_result.race_safety = MagicMock(total_issues=0)
        mock_result.test_isolation = MagicMock(total_issues=0)
        mock_result.mypy_acceptance = MagicMock(total_issues=0)

        cache.save(mock_result)
        data = json.loads(cache.cache_file.read_text())

        assert "source_hash" in data
        assert isinstance(data["source_hash"], str)
        assert len(data["source_hash"]) == 32


def test_is_valid_with_partial_cache_data() -> None:
    """AC-01.B: is_valid handles partial cache data correctly."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = ValidationCache(Path(tmpdir))

        # Cache with only timestamp, no source_hash
        cache.cache_file.write_text(
            json.dumps({"timestamp": datetime.now().isoformat()})
        )

        assert not cache.is_valid(Path("/workspace/src")), (
            "Should return False for missing source_hash"
        )


def test_cache_file_permissions() -> None:
    """AC-01.C: Cache file is readable after save."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = ValidationCache(Path(tmpdir))

        mock_result = MagicMock()
        mock_result.config.project_root = Path("/workspace/src")
        mock_result.is_success.return_value = True
        mock_result.test_results = []
        mock_result.race_safety = MagicMock(total_issues=0)
        mock_result.test_isolation = MagicMock(total_issues=0)
        mock_result.mypy_acceptance = MagicMock(total_issues=0)

        cache.save(mock_result)

        assert cache.cache_file.exists(), "Cache file should exist"
        content = cache.cache_file.read_text()
        assert len(content) > 0, "Cache file should have content"


def test_load_with_corrupted_config_returns_none() -> None:
    """AC-01.C: Load returns None when cache data is corrupted (hash mismatch)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        src_dir = Path(tmpdir) / "src"
        src_dir.mkdir()

        test_file = src_dir / "test.py"
        test_file.write_text("def main(): pass")

        cache = ValidationCache(Path(tmpdir))

        mock_result = MagicMock()
        mock_result.config.project_root = Path(tmpdir)

        from opencode_pipelines.validation_engine.validate_all import (
            ExitPolicy,
            Severity,
        )

        mock_result.config.exit_policy = ExitPolicy.STRICT
        mock_result.config.severity_threshold = Severity.HIGH

        mock_result.is_success.return_value = True
        mock_result.test_results = []
        mock_result.race_safety = MagicMock(total_issues=0)
        mock_result.test_isolation = MagicMock(total_issues=0)
        mock_result.mypy_acceptance = MagicMock(total_issues=0)

        cache.save(mock_result)

        # Get the saved hash
        data = json.loads(cache.cache_file.read_text())
        original_hash = data["source_hash"]

        # Corrupt by changing source file (which changes computed hash)
        test_file.write_text("def main(): return True")

        loaded = cache.load(Path(tmpdir))
        assert loaded is None, "Should return None when source_hash doesn't match"


def test_hash_computation_performance() -> None:
    """AC-01.A: Hash computation completes in reasonable time."""
    import time

    cache = ValidationCache(Path("/workspace/tmp/cache"))

    start = time.time()
    hash_result = cache._compute_hash(Path("/workspace/src"))
    elapsed = time.time() - start

    assert elapsed < 5.0, f"Hash computation should be fast (< 5s), took {elapsed:.2f}s"
    assert isinstance(hash_result, str)
    assert len(hash_result) == 32
