from __future__ import annotations

from enum import Enum
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Optional, Any, TypeAlias

# Protocol imports for type checking
if TYPE_CHECKING:
    from opencode_pipelines.core.interfaces import (
        CommandRunnerProtocol,
        GatingManagerProtocol,
    )

from opencode_pipelines.core.domain_types import PlanStatus, ImplementationStatus, ValidationStatus
from opencode_pipelines.core.models.models import PipelineContext, PipelineMetadata

class QAStatus(str, Enum):
    """QA-specific status values for implementation and validation."""
    NOT_STARTED = 'NOT_STARTED'
    IN_PROGRESS = 'IN_PROGRESS'
    COMPLETE = 'COMPLETE'
    ALL_PASSED = 'ALL_PASSED'
    FAILURES_REMAIN = 'FAILURES_REMAIN'
    NOT_IMPLEMENTED_REMAIN = 'NOT_IMPLEMENTED_REMAIN'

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
    php_file: Optional[Path] = None
    rel_path: Optional[str] = None
    rel_noext: Optional[str] = None

    # Test execution results (MOVED FROM PipelineContext)
    test_exit_code: Optional[int] = None

    # Analysis artifacts (MOVED FROM PipelineContext)
    analysis_file: Optional[Path] = None
    unit_log_override: Optional[Path] = None
    kernel_log_override: Optional[Path] = None

    def to_dict(self) -> dict[str, Any]:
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
            "unit_log_override": str(self.unit_log_override) if self.unit_log_override else None,
            "kernel_log_override": str(self.kernel_log_override) if self.kernel_log_override else None,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "QAMetadata":
        """Deserialize metadata dictionary back to QAMetadata instance."""
        return cls(
            plan_status=PlanStatus(data.get("plan_status", PlanStatus.DRAFT)),
            implementation_status=ImplementationStatus(data.get("implementation_status", ImplementationStatus.NOT_STARTED)),
            validation_status=ValidationStatus(data.get("validation_status", ValidationStatus.NOT_STARTED)),
            strategic_iteration=data.get("strategic_iteration", 1),
            tactical_iteration=data.get("tactical_iteration", 1),
            strategic_max_loops=data.get("strategic_max_loops", 2),
            tactical_max_loops=data.get("tactical_max_loops", 3),
            php_file=Path(data["php_file"]) if data.get("php_file") else None,
            rel_path=data.get("rel_path"),
            rel_noext=data.get("rel_noext"),
            test_exit_code=int(data["test_exit_code"]) if data.get("test_exit_code") else None,
            analysis_file=Path(data["analysis_file"]) if data.get("analysis_file") else None,
            unit_log_override=Path(data["unit_log_override"]) if data.get("unit_log_override") else None,
            kernel_log_override=Path(data["kernel_log_override"]) if data.get("kernel_log_override") else None,
        )

    def rehydrate_from_dict(self, data: dict[str, Any]) -> None:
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
        if 'metadata' in data and isinstance(data['metadata'], dict):
            data = data['metadata']

        field_mappings: dict[str, Any] = {
            'php_file': lambda v: Path(v) if v is not None else None,
            'rel_path': str,
            'rel_noext': str,
            'test_exit_code': lambda v: int(v) if v is not None else None,
            'analysis_file': lambda v: Path(v) if v is not None else None,
            'unit_log_override': lambda v: Path(v) if v is not None else None,
            'kernel_log_override': lambda v: Path(v) if v is not None else None,
        }

        for field_name, converter in field_mappings.items():
            if field_name in data and data[field_name] is not None:
                try:
                    converted_value = converter(data[field_name])
                    setattr(self, field_name, converted_value)
                except Exception as _e:
                    print(f"  ⚠️ Failed to convert {field_name}: {_e}")

# Type alias for clarity when referencing QA-specific context
QACtx: TypeAlias = PipelineContext[QAMetadata]


__all__ = [
    "QAMetadata",
    "QAStatus",
]
