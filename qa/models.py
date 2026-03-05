from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING, TypeAlias

if TYPE_CHECKING:
    from opencode_pipelines.core.domain_types import (
        ImplementationStatus,
        PlanStatus,
        ValidationStatus,
    )
else:
    from opencode_pipelines.core.domain_types import (
        ImplementationStatus,
        PlanStatus,
        ValidationStatus,
    )
from opencode_pipelines.core.models.models import PipelineContext, PipelineMetadata


class QAStatus(str, Enum):
    """QA-specific status values for implementation and validation."""

    NOT_STARTED = "NOT_STARTED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETE = "COMPLETE"
    ALL_PASSED = "ALL_PASSED"
    FAILURES_REMAIN = "FAILURES_REMAIN"
    NOT_IMPLEMENTED_REMAIN = "NOT_IMPLEMENTED_REMAIN"


@dataclass(frozen=False)
class QAMetadata(PipelineMetadata):
    """QA domain metadata extending the core platform base class.

    This demonstrates the decoupled architecture: QA extends PipelineMetadata from core
    without requiring other domains to import QA types. Core provides the platform;
    QA adds domain-specific fields and overrides sensible defaults for QA workflow.

    Sync Requirement:
    -----------------
    When adding fields here that affect checkpoint rehydration (Path conversion,
    type casting), ensure `TestMetadata` in `conftest.py` is updated accordingly.
    This guarantees that core platform tests cover realistic domain usage without
    introducing domain-to-core dependencies.

    Domain-specific file tracking fields (MOVED FROM PipelineContext)
    """

    # Override base class defaults with QA-specific values
    strategic_max_loops: int = 2
    tactical_max_loops: int = 3

    # Domain-specific file tracking fields (MOVED FROM PipelineContext)
    php_file: Path | None = None
    rel_path: str | None = None
    rel_noext: str | None = None

    # Test execution results (MOVED FROM PipelineContext)
    test_exit_code: int | None = None

    # Analysis artifacts (MOVED FROM PipelineContext)
    analysis_file: Path | None = None
    unit_log_override: Path | None = None
    kernel_log_override: Path | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "plan_status": self.plan_status,
            "implementation_status": self.implementation_status,
            "validation_status": self.validation_status,
            "strategic_iteration": self.strategic_iteration,
            "tactical_iteration": self.tactical_iteration,
            "strategic_max_loops": self.strategic_max_loops,
            "tactical_max_loops": self.tactical_max_loops,
            "php_file": str(self.php_file) if self.php_file else None,
            "rel_path": self.rel_path,
            "rel_noext": self.rel_noext,
            "test_exit_code": self.test_exit_code,
            "analysis_file": str(self.analysis_file) if self.analysis_file else None,
            "unit_log_override": str(self.unit_log_override)
            if self.unit_log_override
            else None,
            "kernel_log_override": str(self.kernel_log_override)
            if self.kernel_log_override
            else None,
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> QAMetadata:
        """Deserialize metadata dictionary back to QAMetadata instance."""

        def safe_int(val: object) -> int:
            if val is None:
                return 0
            if isinstance(val, int):
                return val
            return int(str(val))

        def safe_str(val: object) -> str | None:
            if val is None:
                return None
            return str(val)

        def safe_path(val: object) -> Path | None:
            if val is None:
                return None
            return Path(str(val))

        return cls(
            plan_status=PlanStatus(data.get("plan_status", PlanStatus.DRAFT)),
            implementation_status=ImplementationStatus(
                data.get("implementation_status", ImplementationStatus.NOT_STARTED)
            ),
            validation_status=ValidationStatus(
                data.get("validation_status", ValidationStatus.NOT_STARTED)
            ),
            strategic_iteration=safe_int(data.get("strategic_iteration")),
            tactical_iteration=safe_int(data.get("tactical_iteration")),
            strategic_max_loops=safe_int(data.get("strategic_max_loops")),
            tactical_max_loops=safe_int(data.get("tactical_max_loops")),
            php_file=safe_path(data["php_file"]),
            rel_path=safe_str(data.get("rel_path")),
            rel_noext=safe_str(data.get("rel_noext")),
            test_exit_code=safe_int(data["test_exit_code"])
            if data.get("test_exit_code")
            else None,
            analysis_file=safe_path(data["analysis_file"]),
            unit_log_override=safe_path(data["unit_log_override"]),
            kernel_log_override=safe_path(data["kernel_log_override"]),
        )

    def rehydrate_from_dict(self, data: dict[str, object]) -> None:
        """Restore domain-specific fields from checkpoint data.

        This method is called by PipelineContext._rehydrate_from_checkpoint()
        to restore domain-specific state after loading a checkpoint.

        Supports both new nested format and legacy flat format for backward compatibility.

        Args:
            data: Dictionary containing checkpoint context data with
                  php_file, rel_path, analysis_file, etc.

        Side Effects:
            Updates self.php_file, self.rel_path, self.analysis_file,
            self.unit_log_override, self.kernel_log_override in-place

        Example with old format (flat):
            >>> data = {"php_file": "/path.php", "rel_path": "src/File.php"}

        Example with new format (nested in metadata section):
            >>> data = {"metadata": {"php_file": "/path.php"}}

        Raises:
            Exception: Conversion errors are logged but do not fail rehydration
        """
        if "metadata" in data and isinstance(data["metadata"], dict):
            data = data["metadata"]

        def convert_php_file(v: object) -> Path | None:
            return Path(str(v)) if v is not None else None

        def convert_str(v: object) -> str:
            return str(v)

        def convert_test_exit_code(v: object) -> int | None:
            return int(str(v)) if v is not None else None

        converters: dict[str, Callable[[object], object]] = {
            "php_file": convert_php_file,
            "rel_path": convert_str,
            "rel_noext": convert_str,
            "test_exit_code": convert_test_exit_code,
            "analysis_file": convert_php_file,
            "unit_log_override": convert_php_file,
            "kernel_log_override": convert_php_file,
        }

        for field_name in converters:
            if field_name in data and data[field_name] is not None:
                try:
                    converted_value = converters[field_name](data[field_name])
                    setattr(self, field_name, converted_value)  # type: ignore[assignment]
                except Exception as _e:
                    print(f"  ⚠️ Failed to convert {field_name}: {_e}")


# Type alias for clarity when referencing QA-specific context
QACtx: TypeAlias = PipelineContext[QAMetadata]


__all__ = [
    "QAMetadata",
    "QAStatus",
]
