"""Caching mechanism for incremental runs with source hash validation."""

from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from opencode_pipelines.validation_engine.validate_all import SuiteResult


class ValidationCache:
    """Cache validation results for incremental runs.

    This class provides caching functionality to detect changes in source files
    and enable skipping redundant work during incremental runs. It uses MD5 hash
    computation over Python source files (excluding __pycache__) to track changes,
    with configurable TTL enforcement.
    """

    def __init__(self, cache_dir: Path, ttl_hours: int = 24) -> None:
        """Initialize validation cache.

        Args:
            cache_dir: Directory where cache files will be stored
            ttl_hours: Time-to-live for cached results in hours (default: 24)
        """
        self.cache_dir = cache_dir
        self.ttl = timedelta(hours=ttl_hours)
        self.cache_file = cache_dir / "validation_cache.json"

    def _compute_hash(self, project_root: Path) -> str:
        """Compute hash of source files to detect changes.

        Computes MD5 hash over all Python files in the src directory,
        excluding __pycache__ directories to avoid including bytecode changes.

        Args:
            project_root: Root path of the project containing src directory

        Returns:
            Hexadecimal MD5 hash string (32 characters)
        """
        hasher = hashlib.md5()

        for py_file in (project_root / "src").rglob("*.py"):
            if "__pycache__" not in str(py_file):
                content = py_file.read_bytes()
                hasher.update(content)

        return hasher.hexdigest()

    def is_valid(self, project_root: Path) -> bool:
        """Check if cached results are still valid.

        Validates both TTL expiration and source hash match to determine
        if cached results can be reused.

        Args:
            project_root: Root path of the project for hash computation

        Returns:
            True if cache is valid (not expired and source unchanged), False otherwise
        """
        if not self.cache_file.exists():
            return False

        try:
            cache_data_dict = json.loads(self.cache_file.read_text())

            cached_time = datetime.fromisoformat(cache_data_dict["timestamp"])
            if datetime.now() - cached_time > self.ttl:
                return False

            current_hash = self._compute_hash(project_root)
            source_hash_value = cache_data_dict.get("source_hash")
            assert isinstance(source_hash_value, str) or source_hash_value is None
            return source_hash_value == current_hash

        except (json.JSONDecodeError, KeyError):
            return False

    def load(self, project_root: Path | None = None) -> dict[str, str] | None:
        """Load cached results.

        Args:
            project_root: Root path of the project for hash validation.
                         If None, uses current working directory.

        Returns:
            Dictionary containing cached data if valid, None otherwise
        """
        check_root = project_root if project_root is not None else Path.cwd()

        if not self.is_valid(check_root):
            return None

        cache_data_dict = json.loads(self.cache_file.read_text())

        return {
            "timestamp": str(cache_data_dict["timestamp"]),
            "source_hash": str(cache_data_dict["source_hash"]),
            "config": cache_data_dict.get("config", {}),
            "summary": cache_data_dict.get("summary", {}),
        }

    def save(self, result: "SuiteResult") -> None:
        """Save results to cache.

        Serializes validation result summary (not full results) to avoid
        cache bloat. Stores timestamp, source hash, configuration, and
        summary metrics.

        Args:
            result: SuiteResult object with config, test_results, and validation fields
        """
        self.cache_dir.mkdir(parents=True, exist_ok=True)

        exit_policy_value = None
        severity_threshold_value = None

        if hasattr(result.config, "exit_policy"):
            policy = result.config.exit_policy
            if hasattr(policy, "value"):
                exit_policy_value = str(policy.value)
            else:
                exit_policy_value = str(policy)

        if hasattr(result.config, "severity_threshold"):
            severity = result.config.severity_threshold
            if hasattr(severity, "value"):
                severity_threshold_value = str(severity.value)
            else:
                severity_threshold_value = str(severity)

        is_success_result = False
        if callable(getattr(result, "is_success", None)):
            try:
                is_success_result = bool(result.is_success())
            except (TypeError, ValueError):
                is_success_result = True

        test_results_count = 0
        if hasattr(result, "test_results"):
            try:
                test_results_count = len(result.test_results)
            except (TypeError, AttributeError):
                test_results_count = 0

        total_violations = 0
        validators = [result.race_safety, result.test_isolation, result.mypy_acceptance]
        for v in validators:
            if v is not None:
                violations = getattr(v, "total_issues", 0)
                if hasattr(violations, "__int__"):
                    total_violations += int(violations)

        cache_data = {
            "timestamp": datetime.now().isoformat(),
            "source_hash": self._compute_hash(result.config.project_root),
            "config": {
                "exit_policy": exit_policy_value,
                "severity_threshold": severity_threshold_value,
            },
            "summary": {
                "is_success": is_success_result,
                "test_results_count": test_results_count,
                "total_violations": total_violations,
            },
        }

        self.cache_file.write_text(json.dumps(cache_data, indent=2))
