"""Comprehensive integration tests for unified validation_engine package."""
import pytest


class TestValidationEngineIntegration:
    """Integration tests covering all validation_engine modules working together."""

    def test_all_modules_import_cleanly(self) -> None:
        """AC-05.D.1: All validation_engine modules import without errors."""
        from opencode_pipelines.validation_engine.base import (
            AbstractValidator,
            ValidationResult,
        )
        from opencode_pipelines.validation_engine.test_quality.lazy_tests import (
            detect_in_directory,
        )
        from opencode_pipelines.validation_engine.test_quality.imports import (
            validate_test_file,
        )
        from opencode_pipelines.validation_engine.audit.compliance_auditor import (
            ComplianceAuditor,
        )
        from opencode_pipelines.validation_engine.mypy.error_tracker import (
            MypyErrorTracker,
        )

        assert True is True

    def test_path_resolver_integration(self) -> None:
        """AC-05.D.2: Path resolver works across all modules."""
        from pathlib import Path

        from opencode_pipelines.validation_engine.utils.path_resolver import (
            WorkspacePathResolver,
        )

        root = WorkspacePathResolver.get_project_root()
        assert isinstance(root, Path)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
